# Watching without stopping

Act I 03 introduced `strace` with a warning: it works by *stopping* the program at every system call, "so it can badly slow a busy process". It promised a near-free way to watch the same events from inside the kernel, once kernel hooks made sense. Act XI has now shown everything that can be seen from outside a process. This act opens the kernel's own instrument.

Here is the situation. Checkout is slow, and someone attaches `strace` to the production process to find out which system call is slow. Checkout gets much slower while they look. The tool they used to investigate the slowness has become the slowness.

> **Predict first —** commit to an answer for each.
> **(a)** A server makes about 90 system calls per request. Attaching `strace` to it, will each request take 5% longer, twice as long, or ten times as long?
> **(b)** `strace` counts the server's `read()` calls. A second tool counts them from inside the kernel. Will the two counts agree?
> **(c)** The second tool runs a small program inside the kernel on every system call made by *any* process. Why could that cost less than `strace`, which only watches one?

### The map: two ways to see a system call

```
 strace (ptrace)                               bpftrace (eBPF)
 ───────────────                               ───────────────
 checkout calls read()                         checkout calls read()
   → the kernel STOPS checkout                   → the kernel runs a tiny program
   → wakes strace, which reads the call            at that point, adds 1 to a counter,
   → strace lets checkout continue                 and carries on; checkout never stops
   (twice per call: on the way in and out)       strace-style output is read later, from the counter
```

| | `strace` | `bpftrace` |
|---|---|---|
| Where it runs | a separate process | a program loaded into the kernel |
| What a system call costs it | two stops of the traced program, and two switches to `strace` | one run of a small program, inside the call |
| What it can watch | one process and its children | any process, at any of thousands of points |

One more thing belongs on the map: what "the kernel" means in this lab. Both kind nodes are containers, and they share one kernel, the Docker virtual machine's:

```
 your Mac
 └ Docker's virtual machine: ONE Linux kernel     ← every probe in this act runs here
   ├ netlab-control-plane (a container)  → kube-apiserver, etcd, …
   └ netlab-worker (a container)         → checkout, load, the debug Pod
```

So a probe started from a debug Pod on the worker sees the whole kernel, including the control plane's processes. On a real cluster, each node is a machine with its own kernel, and a probe sees only that node.

`bpftrace` writes a small eBPF program for you from one line of text (Act V 04b named eBPF as what Cilium is built on). Each line says *where* to run and *what* to do there.

### The bench

The same `netlab` cluster. `checkout` is a Python server that reads a file 256 bytes at a time on every request, so that each request makes many system calls, like a real service. It runs under its own process name, `checkout`, so a tool on the node can tell it from any other Python program. `load` times 1,000 requests with `curl`'s own clock, `%{time_total}`.

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act12.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
mkdir -p watching && cd watching
cat >| server.py <<'EOF'
import http.server

class Checkout(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        with open("/etc/services", "rb", buffering=0) as f:   # real work: read a file 256 bytes at a time
            while f.read(256):                                # one read() system call per chunk
                pass
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok\n")
    def log_message(self, *a): pass

http.server.ThreadingHTTPServer(("0.0.0.0", 8080), Checkout).serve_forever()
EOF
NODE=$(kubectl get nodes -o jsonpath='{.items[-1:].metadata.name}')
kubectl create configmap checkout --from-file=server.py
kubectl apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata: {name: checkout, labels: {app: checkout}}
spec:
  nodeName: $NODE
  containers:
  - name: c
    image: python:3.12-slim
    command: ["sh", "-c", "cp /usr/local/bin/python3 /tmp/checkout && exec /tmp/checkout /app/server.py"]   # its own process name
    volumeMounts: [{name: app, mountPath: /app}]
  volumes: [{name: app, configMap: {name: checkout}}]
---
apiVersion: v1
kind: Service
metadata: {name: checkout}
spec:
  selector: {app: checkout}
  ports: [{port: 8080}]
EOF
kubectl run load --image=nicolaka/netshoot -- sleep 3600
kubectl wait --for=condition=Ready pod/checkout pod/load --timeout=180s
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse, so the commands work a second time. This act keeps its own kubeconfig file, as Act XI did, so that its commands never depend on what another act left behind.) `checkout` runs on the last node in the list, `NODE`, so that you know where to look for it.

```bash
# [mac]
bench() { kubectl exec load -- sh -c 'for i in $(seq 1000); do curl -s -o /dev/null -w "%{time_total}\n" checkout:8080; done \
  | awk "{ s += \$1 } END { printf \"1000 requests: %.2f ms each\\n\", s }"'; }
bench
```

```
1000 requests: 2.40 ms each
```

`awk` adds up the 1,000 times, in seconds; a sum of 1,000 seconds-values is the average in milliseconds. About 2.4 ms per request with nothing watching.

### strace: the stopping way

Get a shell on that node with `kubectl debug node/` and the `sysadmin` profile (Act V 08d), which shares the node's processes. Find `checkout`'s process ID there, attach `strace` in the background, and run the same 1,000 requests. `-c` makes `strace` count calls instead of printing each one, and `-f` follows every thread:

```bash
# [mac]
kubectl debug node/$NODE --profile=sysadmin --image=nicolaka/netshoot -- sleep 3600 >/dev/null
sleep 5
DBG=$(kubectl get pods -o name | grep node-debugger | tail -1)
kubectl wait --for=condition=Ready $DBG --timeout=120s >/dev/null
PID=$(kubectl exec $DBG -- pgrep -f /app/server.py)
echo "checkout's PID on the node: $PID"
kubectl exec $DBG -- sh -c "strace -f -c -p $PID -o /tmp/strace.txt >/dev/null 2>&1 & echo \$! > /tmp/strace.pid"
sleep 2
bench
kubectl exec $DBG -- sh -c 'kill -INT $(cat /tmp/strace.pid); sleep 2; head -12 /tmp/strace.txt; tail -2 /tmp/strace.txt'
```

```
checkout's PID on the node: 671970
1000 requests: 5.08 ms each
% time     seconds  usecs/call     calls    errors syscall
------ ----------- ----------- --------- --------- ----------------
 55.71    0.587229         584      1005           ppoll
 16.83    0.177387           3     52000           read
 11.96    0.126033          13      9027      2336 futex
  3.04    0.032058          32      1000           clone3
  2.37    0.024947          12      2000           sendto
  1.85    0.019493           4      4000           rt_sigprocmask
  1.01    0.010611           5      2000           close
  0.94    0.009894           9      1000           shutdown
  0.84    0.008898           8      1000           recvfrom
  0.78    0.008217           8      1000           set_robust_list
------ ----------- ----------- --------- --------- ----------------
100.00    1.054073          12     84032      2336 total
```

**More than twice as slow: 5.08 ms instead of 2.40.** That answers (a). `head -12` shows the top ten calls and `tail -2` the total: 84,032 calls, about 84 per request, and 52 of them are `read()`: one for each 256-byte piece of the file, and a last one that finds the end of it. Each one stopped `checkout` twice. The added 2.7 ms per request is about 32 microseconds for every system call: the price of stopping a process and switching to another one, paid about 16,500 times a second. (The top row, `ppoll`, is the server waiting for the next connection. Its time is waiting, not work, which is exactly the trap in the situation above: the busiest-looking row is not the slow one.) Detach, and the speed comes back:

```bash
# [mac]
bench
```

```
1000 requests: 2.07 ms each
```

(Faster than the first run: from one run of 1,000 requests to the next, the time moves by a few tenths of a millisecond either way.)

### bpftrace: the kernel's own counter

Install `bpftrace` in the same debug container. It also needs the kernel's tracing filesystem, which holds the list of places a probe can attach; the node has it, but the debug container doesn't see it until you mount it:

```bash
# [mac]
kubectl exec $DBG -- sh -c 'apk add -q bpftrace && mount -t tracefs tracefs /sys/kernel/tracing && bpftrace --version'
```

```
bpftrace v0.26.0
```

A probe attaches at a named point in the kernel. There are two kinds you will use most, and the kernel offers thousands of each:

```bash
# [mac]
kubectl exec $DBG -- bpftrace -l 'tracepoint:syscalls:sys_enter_read'
kubectl exec $DBG -- bpftrace -l 'kprobe:vfs_read'
kubectl exec $DBG -- sh -c "bpftrace -l 'tracepoint:*' | wc -l; bpftrace -l 'kprobe:*' | wc -l"
```

```
tracepoint:syscalls:sys_enter_read
kprobe:vfs_read
3066
58234
```

| Kind | What it is | Stays the same across kernel versions? |
|---|---|---|
| **tracepoint** | a point the kernel's authors marked on purpose, with named fields | yes: it's a promise |
| **kprobe** | the start of almost any kernel function, such as `vfs_read`, which every file read goes through | no: functions get renamed and removed |

Prefer a tracepoint when one exists. Here is a kprobe anyway, counting `vfs_read` calls by process name for three seconds. `comm` is the calling process's short name (at most 15 characters), `@` is a map, a table the probe adds to, and `count()` adds one. The second probe, `interval:s:3`, is a timer that ends the run; `Attached 2 probes` is `bpftrace` reporting both:

```bash
# [mac]
kubectl exec $DBG -- bpftrace -e 'kprobe:vfs_read { @[comm] = count(); } interval:s:3 { exit(); }' | sort -t: -k2 -n | tail -4
```

```
Attached 2 probes
@[containerd]: 788
@[kube-apiserver]: 940
@[kubelet]: 2546
@[containerd-shim]: 3488
```

Now count `checkout`'s system calls while the same 1,000 requests run. Two tracepoints: `raw_syscalls:sys_enter` fires on every system call, and `sys_enter_read` on every `read()`. `/comm == "checkout"/` is a filter: the program adds to the counter only when the calling process has that name. `-o` writes the result to a file, and `kill -INT` ends `bpftrace` the way Ctrl-C would, which makes it print its maps:

```bash
# [mac]
kubectl exec $DBG -- sh -c "bpftrace -e 'tracepoint:raw_syscalls:sys_enter /comm == \"checkout\"/ { @calls = count(); }
  tracepoint:syscalls:sys_enter_read /comm == \"checkout\"/ { @reads = count(); }' -o /tmp/bt.txt >/dev/null 2>&1 & echo \$! > /tmp/bt.pid"
sleep 5
bench
kubectl exec $DBG -- sh -c 'kill -INT $(cat /tmp/bt.pid); sleep 3; cat /tmp/bt.txt'
```

```
1000 requests: 2.22 ms each


@calls: 88919
@reads: 52000
```

**2.22 ms per request: no slowdown you can measure.** And exactly **52,000** `read()` calls, the same count `strace` gave. That answers (b). The totals are close but not equal, 88,919 against 84,032, because the two tools counted over different windows: `bpftrace` was already counting for five seconds before the requests started, and `strace` stopped the moment it was interrupted. The reads, all made by the 1,000 requests, match exactly.

It also answers (c). The filter runs on *every* system call in the kernel, from every process on both nodes, and it still costs nothing measurable, because it runs inside the call: no process stops, nothing switches, and the only work is a comparison and an addition. `strace` watched one process and paid two switches per call.

### What this cannot see

- **Arguments and timing, for free.** Counting is cheap. Printing every call's arguments, as `strace` does without `-c`, sends a line out of the kernel per call, and that costs again.
- **Inside the program.** These probes are in the kernel. A function inside Python, or inside your code, is a different kind of probe (Act XII 05).
- **On a machine where you can't load programs into the kernel.** That took the `sysadmin` profile, a privileged container on the node. Lesson 06 is about who may do this.

### Tear it down

```bash
# [mac]
kubectl delete $DBG
kubectl delete pod checkout load
kubectl delete service checkout
kubectl delete configmap checkout
kubectl get all
cd .. && rm -rf watching
```

Only `service/kubernetes` should be left.

> **Check yourself**
>
> 1. Why does `strace` slow a program down, and why twice per system call?
> 2. `strace` and `bpftrace` counted the same 52,000 reads. Why did only one of them slow `checkout`?
> 3. What is the difference between a tracepoint and a kprobe, and which should you prefer?
> 4. What does `/comm == "checkout"/` do, and on which system calls does it run?
> 5. Why did the debug container need `mount -t tracefs`?

> **You understand this when you can** measure what `strace` costs a busy process; count the same calls with `bpftrace` and see them agree at no measurable cost; and choose between a tracepoint and a kprobe for a question you have.

**New words:** bpftrace · kprobe and tracepoint

**Where you are now:** you can watch a program's system calls on a live node without slowing it, by running a small program inside the kernel instead of stopping the process.

**Which raises:** `bpftrace` just loaded programs into the kernel and took them away again. Cilium, Falco and Docker Desktop load their own and leave them there. **What is loaded in this kernel right now, and who put it there?**

---

↑ **[Act XII overview](README.md)** · Next: **[What got loaded](02-what-got-loaded.md)** →
