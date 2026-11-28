# Diagnose it — Act XII

Three drills, from failures this act's lessons actually hit. In every one, the tool runs and the kernel is fine; what's wrong is where the tool is standing. This act's method, in the place where Act V has five questions:

1. **Can the tool see the kernel's list of probe points?** (Is `tracefs` mounted where it's looking?)
2. **Whose numbers is it using?** A process ID, a cgroup path and a process name each depend on which namespace you read them from.
3. **What does watching cost?** A tool that stops the process changes the thing you're measuring.

Each drill runs from a debug Pod on a node, set up as in lesson 01:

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

---

↑ **[Act XII overview](README.md)** · Prev: **[Test yourself](test-yourself.md)**
