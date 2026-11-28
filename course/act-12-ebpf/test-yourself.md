# Test yourself — Act XII

Eleven questions over the three lessons written so far. Answer out loud or on paper *before* opening each answer. Questions 1–4 are lesson 01, 5–8 are lesson 02, 9–11 are lesson 06.

---

**1.** `strace -c -p <pid>` made a server's requests take 5.08 ms instead of 2.40. Where does the extra time go?

<details>
<summary>Answer</summary>

Into stopping the program. `strace` uses `ptrace`. On every system call, on the way in and on the way out, the kernel stops the traced program and wakes `strace`, which reads the call and lets it continue. The server made about 84 system calls a request. Each cost two stops and two switches between processes, about 30 microseconds in all.
</details>

**2.** `bpftrace` counted exactly the same 52,000 `read()` calls, with no measurable slowdown, although its filter ran on every system call of every process on the node. Why was it cheaper than `strace`, which watched one process?

<details>
<summary>Answer</summary>

It ran inside the system call. The kernel runs the small program at the tracepoint, which compares the process name and adds one to a counter, and carries on. Nothing stops and nothing switches to another process. `strace` paid for two process switches per call; `bpftrace` paid for a comparison and an addition.
</details>

**3.** You want to count every file read on a node. You can attach to `tracepoint:syscalls:sys_enter_read` or to `kprobe:vfs_read`. Which do you prefer for a dashboard you'll keep for a year, and why?

<details>
<summary>Answer</summary>

The tracepoint. A tracepoint is a point the kernel's authors marked on purpose and promise to keep, with named fields. A kprobe attaches to the start of a kernel function, and functions are renamed, split or removed between kernel versions. Use a kprobe when no tracepoint answers the question.
</details>

**4.** In a `kubectl debug node/` Pod, `bpftrace` stops with `Error reading events from /sys/kernel/tracing/available_events (No such file or directory)`, though the node's kernel has the tracepoint you asked for. What's missing?

<details>
<summary>Answer</summary>

The kernel's tracing filesystem. The list of tracepoints lives in `tracefs`, which the debug container doesn't see until you mount it: `mount -t tracefs tracefs /sys/kernel/tracing`. The tracepoint exists; the container had no way to look it up.
</details>

**5.** A fresh kind node had 103 eBPF programs loaded, 92 of them `cgroup_device`. What does a `cgroup_device` program decide, and who loaded most of them?

<details>
<summary>Answer</summary>

Whether a process in that cgroup may open a device, such as `/dev/null` or a disk. systemd loaded one for each unit (`sd_devices`), and runc loaded one for each container, built from the container's device list. Every container's device allowlist is a program the kernel runs on each `open` of a device.
</details>

**6.** Forty-one programs in `bpftool prog show` have no name and the same tag. What does that tell you?

<details>
<summary>Answer</summary>

That they are 41 copies of exactly the same instructions. A program with no name is listed by its tag, a fingerprint of its instructions. Containers with identical device lists get identical filters from runc, so their programs share a tag.
</details>

**7.** `bpftrace -e 'kprobe:vfs_read { @reads[comm] = count(); }'` creates a map of type `percpu_hash`. Why per CPU, and what does `bpftrace` do about it?

<details>
<summary>Answer</summary>

So that no two CPUs ever wait for each other to add one to the same counter: each CPU has its own copy of every value. `bpftool map dump` shows a value for each CPU. When `bpftrace` prints the map, it adds the CPUs' values together.
</details>

**8.** A program made of one instruction, `exit`, is refused with `R0 !read_ok` and error 13. Explain the refusal.

<details>
<summary>Answer</summary>

Register `r0` holds a program's return value. The verifier walks every path through a program before it may run, and on this program's only path `r0` is read (by `exit`) without ever having been written. Reading a register that was never set is forbidden, so the load fails with permission denied and the program never runs. `r0 = 0; exit` loads.
</details>


**9.** Root in an ordinary Pod runs `bpftrace` and gets `Missing CAP_BPF capability`. What is the least you can add, short of `privileged`?

<details>
<summary>Answer</summary>

Two capabilities, `BPF` (load programs and create maps) and `PERFMON` (attach them to tracing points), plus the node's `tracefs` mounted into the Pod. Root without them has the container runtime's default set, which includes neither.
</details>

**10.** Your Pod with those two capabilities is refused in another namespace with `violates PodSecurity "baseline:latest"`. Which two things in it does `baseline` object to, and why is that reasonable?

<details>
<summary>Answer</summary>

The added capabilities and the `hostPath` volume. A program loaded with `BPF` and `PERFMON` can read any process's memory on the node through probes, so `baseline` treats it as privileged. eBPF tools run only in namespaces deliberately exempted from it.
</details>

**11.** `fentry:vfs_read { @bytes = hist(args.count); }` works, and the same idea with a plain kprobe would need `arg2`. What makes the difference?

<details>
<summary>Answer</summary>

BTF, the kernel's own description of its types at `/sys/kernel/btf/vmlinux`. `fentry` uses it to name each argument of `vfs_read` and know its type, so `args.count` is the byte count. A kprobe sees only registers, so you would have to know from the source that the third one is the count.
</details>

---

↑ **[Act XII overview](README.md)** · Prev: **[The limits](06-the-limits.md)** · Next: **[Diagnose it](diagnose.md)** →
