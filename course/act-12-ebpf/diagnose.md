# Diagnose it — Act XII

Six drills, from failures this act's lessons actually hit. In every one, the tool runs and the kernel is fine; what's wrong is where the tool is standing. This act's method, in the place where Act V has five questions:

1. **Can the tool see the kernel's list of probe points?** (Is `tracefs` mounted where it's looking?)
2. **Whose numbers is it using?** A process ID, a cgroup path and a process name each depend on which namespace you read them from.
3. **What does watching cost?** A tool that stops the process changes the thing you're measuring.
4. **Is something earlier already deciding?** A program that runs before your tool, at an interface or inside `connect()`, can drop or rewrite what your tool would have shown you.

Drills 1 to 3 run from a debug Pod on a node, set up as in lesson 01. Drills 4 to 6 are read from the outputs of lessons 03, 04b and 05:

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act12.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
NODE=$(kubectl get nodes -o jsonpath='{.items[-1:].metadata.name}')
kubectl debug node/$NODE --profile=sysadmin --image=nicolaka/netshoot -- sleep 3600
sleep 5   # kubectl debug returns before the Pod exists
DBG=$(kubectl get pods -o name | grep node-debugger | tail -1)
kubectl wait --for=condition=Ready $DBG --timeout=120s
kubectl exec $DBG -- apk add -q bpftrace bpftool
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse.)

---

## Drill 1 — the tracepoint that "doesn't exist"

A colleague runs:

```bash
# [mac]
kubectl exec $DBG -- bpftrace -e 'tracepoint:syscalls:sys_enter_openat { @[comm] = count(); } interval:s:2 { exit(); }'
```

```
ERROR: Failed to open kernel function info: Error reading events from /sys/kernel/tracing/available_events (No such file or directory)
command terminated with exit code 1
```

The node's kernel certainly has `sys_enter_openat`. What is missing, and what is the one command that fixes it? (Older `bpftrace` versions say `tracepoint not found: syscalls:sys_enter_openat` for the same cause.)

<details>
<summary>Answer</summary>

The tracing filesystem. The kernel publishes its list of tracepoints in `tracefs`, and the debug container doesn't have it mounted, so `bpftrace` can't read `available_events`, the file that lists them. Mount it, then rerun:

```bash
# [mac]
kubectl exec $DBG -- mount -t tracefs tracefs /sys/kernel/tracing
```

Question 1 of the method: the tool couldn't see the list, so it reported that the probe point was missing.
</details>

## Drill 2 — the filter that matches nothing

Start lesson 01's `checkout` and `load` again first (its bench block), so there is a busy process to watch. You find `checkout`'s process ID from the debug Pod with `pgrep`, and filter on it:

```bash
# [mac]
PID=$(kubectl exec $DBG -- pgrep -f /app/server.py)
kubectl exec $DBG -- bpftrace -e "tracepoint:raw_syscalls:sys_enter /pid == $PID/ { @calls = count(); } interval:s:3 { exit(); }"
```

With `bpftrace` 0.26, every event prints this, and no count ever appears:

```
WARNING: Invalid argument
Additional Info - helper: get_ns_current_pid_tgid, retcode: -22
```

`checkout` was busy the whole time. Why does a filter on its own process ID match nothing?

<details>
<summary>Answer</summary>

Because the process has more than one ID. It has three here: one in its own container's namespace, one in the kind node's namespace (a kind node is a container), and one in the Docker virtual machine's root namespace, which is where the kernel's probes run. `pgrep` in the node's debug Pod returns the middle one. `bpftrace` 0.26 tries to translate the kernel's number into the namespace it was started in, and here that translation fails on every event. It's Act V 08b's "The same process, a different number", one level further down.

The fix in lesson 01: filter on something that doesn't depend on a namespace, such as the process name (`/comm == "checkout"/`), after giving the process a name of its own.
</details>

## Drill 3 — the investigation that caused the incident

Checkout's p99 doubles at 14:05. At 14:04, someone attached `strace -f -p` to the checkout process "to see which system call is slow". The trace shows nothing unusual: `ppoll`, `read`, `futex`. What do you tell them, and what would you run instead?

<details>
<summary>Answer</summary>

That `strace` was the slowdown. Lesson 01 measured it: on a server making about 84 system calls per request, attaching `strace` took requests from 2.40 ms to 5.08 ms, because the kernel stops the process twice for every call. Detach it now. To count or time the same calls, use `bpftrace` on a tracepoint, which counted the same 52,000 reads with no measurable slowdown. Question 3 of the method: the cost of watching is part of what you see.
</details>

## Drill 4 — the packets nobody can see

A node is being flooded from `172.19.0.5`, and a colleague says they have already blocked it. You check while the flood runs:

```bash
# [mac]
kubectl exec $DBG -- timeout 4 tcpdump -ni eth0 -c 100000 src 172.19.0.5 2>&1 | grep -E 'captured|received'
kubectl exec $DBG -- sh -c "iptables-save | grep -c 172.19.0.5; true"
```

```
0 packets captured
0 packets received by filter
0
```

No packets arrive, and there is no rule. Is the flood over? Where do you look, and what will you find?

<details>
<summary>Answer</summary>

Not necessarily: question 4 of the method. An XDP program on the interface runs before `tcpdump` takes its copy and before `iptables`, so a packet it drops reaches neither. Ask the interface:

```bash
# [mac]
kubectl exec $DBG -- bpftool net show dev eth0 | head -2
```

```
xdp:
eth0(11) generic id 4381
```

Then `bpftool prog dump xlated id 4381` shows what it drops, and `bpftool prog show id 4381`, with `kernel.bpf_stats_enabled=1`, how many packets it has seen. That's lesson 03's program. Whether the flood is over, only the program's run count can say.
</details>

## Drill 5 — the policy that isn't anywhere

On the Cilium cluster from lesson 04, `client` can't reach `web`. You check the node the way Act IV taught you:

```bash
# [mac]
docker exec ebpf-worker sh -c "iptables-save | grep -c -E '$WEB|$FRONT'; nft list ruleset 2>/dev/null | grep -c -E '$WEB|$FRONT'; true"
```

```
0
0
```

No rule has `web`'s or `frontend`'s address, and `conntrack -L` has no entry for `web` either. Is anything refusing `client`? How do you find out, by name?

<details>
<summary>Answer</summary>

Question 4 of the method again: Cilium's program on `web`'s interface decides, from `web`'s policy map, before any of those tools would see a thing. `cil cilium-dbg bpf policy get <web's endpoint>` shows what's allowed, and with Hubble on, the refusal itself:

```bash
# [mac]
cil hubble observe --verdict DROPPED --last 2
```

```
Nov 29 00:29:35.879: default/client:40134 (ID:9277) <> default/web:8080 (ID:48032) Policy denied DROPPED (TCP Flags: SYN)
Nov 29 00:29:36.903: default/client:40134 (ID:9277) <> default/web:8080 (ID:48032) policy-verdict:none TRAFFIC_DIRECTION_UNKNOWN DENIED (TCP Flags: SYN)
```

A NetworkPolicy lets only `app=frontend` in, and `client` doesn't have that label. That's lesson 04b. On a Cilium node, connections are tracked in Cilium's own map, `cilium-dbg bpf ct list global`, not the kernel's conntrack.
</details>


## Drill 6 — the slow request with no slow hop

On-call sees `catalogue`'s p99 at 300 ms in Beyla's metrics, opens a slow trace, and finds:

```
HTTPClient 200 /price/132 hops-verify/catalogue took=300.823083ms request=120B trace=6cb10ab4cbea1cb8d4d8f87d81030a2a span=f1afc70458538010 parent=4677581d05fea8f1
HTTP 200 /items/132 hops-verify/catalogue took=301.948209ms request=82B trace=6cb10ab4cbea1cb8d4d8f87d81030a2a span=4677581d05fea8f1 parent=0000000000000000
```

The call to `pricing` took 300 ms, but searching for this trace on `pricing`'s node finds nothing, so there's no `pricing` span to open. Is `pricing` slow, or the network between them? What's missing, and what would fill it?

<details>
<summary>Answer</summary>

`pricing`'s span exists, in a trace of its own: with no `traceparent` on the wire, `pricing`'s Beyla started a new trace (parent `0000000000000000`), exactly Act XI 06's two traces. Question 2 of the method: whose numbers? The trace IDs are local to each node's Beyla. Either turn on Beyla's `context_propagation: all`, which writes the header into `catalogue`'s requests (lesson 05: each grew from 120 bytes to 190), or have the services forward `traceparent` themselves. Then `pricing`'s span joins the trace, and its own duration says whether `pricing` or the network took the time. Lesson 05's `pricing` sleeps 300 ms one time in four, so it was `pricing`. Even then, Beyla can't say *why*: its span is empty inside.
</details>

---

↑ **[Act XII overview](README.md)** · Prev: **[Test yourself](test-yourself.md)**
