# Test yourself — Act XII

Twenty-eight questions over the act's eight lessons. Answer out loud or on paper *before* opening each answer. Questions 1–4 are lesson 01, 5–8 lesson 02, 9–11 lesson 02b, 12–15 lesson 03, 16–19 lesson 04, 20–22 lesson 04b, 23–25 lesson 05, and 26–28 lesson 06.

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

**9.** A vendor's agent sends HTTPS through OpenSSL, and a capture on the wire shows only the host name, the sizes and the timing. Where does its request still exist as plain text, and how does a probe read it without the key?

<details>
<summary>Answer</summary>

In the agent's memory, until OpenSSL encrypts it. A uprobe on the start of `SSL_write_ex` (and `SSL_write`, for older programs) runs before the function does, so it reads the buffer the agent passed in: the second argument, of the length given by the third. The probe needs root on the node, not the key, and the agent isn't changed.
</details>

**10.** The uprobe was placed on the agent's `libssl.so.3`, yet it also printed `HTTP/1.1 200 OK` from the provider, a different process in a different Pod. Why?

<details>
<summary>Answer</summary>

A uprobe is placed on a function in a *file*, not in one process. The provider runs the same image, so it maps the same `libssl.so.3`, and every process on the node that encrypts with that file hits the probe.
</details>

**11.** The same probe finds nothing to attach to in `kube-apiserver`. What is different about it, and what do tools such as Beyla do about it?

<details>
<summary>Answer</summary>

`kube-apiserver` is a statically linked Go program. Go's TLS code is compiled into each program, so there is no shared `libssl` and no `SSL_write` to stop at. Tools that read Go's TLS carry a separate probe for Go's own functions, found inside each program, whose addresses change with every build.
</details>

**12.** A rule `iptables -I INPUT -s <flooder> -j DROP` dropped every packet of a flood, yet `ip_rcv` still took about 540 ns a packet, against 735 with no rule. Moving the same rule to `-t raw PREROUTING` took it to about 150. Why does the position matter so much?

<details>
<summary>Answer</summary>

Because a drop saves only the work after it. By `INPUT`, the kernel has already run the `raw` and `mangle` tables, looked the packet up in conntrack and made the routing decision. `raw` `PREROUTING` is the first table of the first hook, before conntrack, so a drop there skips nearly all of it.
</details>

**13.** An XDP program reads the IPv4 source address at bytes 26 to 29 of the packet. Without three instructions that compare the packet's start plus 34 with its end, the verifier refuses it with `invalid access to packet`. What is it protecting against?

<details>
<summary>Answer</summary>

Reading past the end of the packet. A packet might be shorter than 34 bytes (14 of Ethernet and 20 of IPv4), and the verifier must prove every read stays inside it. The comparison proves it on the path that reads; the other path returns `XDP_PASS` without reading.
</details>

**14.** On a kind node, `ip link set dev eth0 xdpdrv …` fails with `Peer MTU is too large to set XDP`, and `xdpgeneric` works. What did you give up?

<details>
<summary>Answer</summary>

The place where XDP saves the most. Native mode runs inside the network card's driver, before the kernel builds its record of the packet (the skb). Generic mode runs just after the skb is built, though still before `tcpdump`, `tc` and every `iptables` table. The `veth` driver runs XDP natively only when the MTU of its other end fits in a page, and kind's network uses 65,535.
</details>

**15.** Packets to a node are vanishing. `tcpdump` on its interface shows none of them, and `iptables-save` has no rule that mentions their source. What do you check, and why did the two usual tools miss it?

<details>
<summary>Answer</summary>

`bpftool net show` (or `ip link show`) for an XDP program on the interface, then `bpftool prog dump xlated` to read what it does. XDP runs before `tcpdump` takes its copy and before the IPv4 layer where `iptables` lives, so a packet it drops reaches neither. How many it dropped is known only if the program counts them itself.
</details>

**16.** On a cluster with kube-proxy in `iptables` mode, adding a thousand Services took a new connection from 7 to about 14 microseconds, though the connection went to a Pod's own address and used no Service at all. Why?

<details>
<summary>Answer</summary>

Every new connection's first packet walks the `nat` table's `KUBE-SERVICES` chain, one rule per Service port, compared in order. A connection that matches no Service is compared with every rule before it falls out of the bottom, so it pays for all of them. Later packets of the connection don't: conntrack remembers the decision.
</details>

**17.** With Cilium replacing kube-proxy, the same thousand Services left new connections at 8 to 9 microseconds, and all of them were in Cilium's map a second after `kubectl apply`, where kube-proxy took 45. What changed about how a Service is found?

<details>
<summary>Answer</summary>

A Service became an entry in a map (`cilium_lb4_services_v2`), keyed by its address and port. Finding one is a single lookup by that key, which costs about the same however many entries there are, and adding a Service adds entries rather than rewriting a list of rules.
</details>

**18.** On a Cilium node, `getpeername()` in a client says it is connected to the Service's address, port 80, but `tcpdump` on the client's own interface shows its SYN going to a Pod's address, port 8080. Explain both.

<details>
<summary>Answer</summary>

Socket-level load balancing. `cil_sock4_connect`, attached to the node's root cgroup, runs inside the `connect()` call, looks the Service up and rewrites the destination to a backend before any packet exists. `cil_sock4_getpeername` rewrites the answer back, so the program still sees the address it asked for. A capture on a Cilium node shows backends, never Service addresses.
</details>

**19.** `bpftool net show` on a Cilium node lists no XDP programs but many `tcx/ingress` and `tcx/egress` ones. Where do those run, compared with lesson 03's XDP program?

<details>
<summary>Answer</summary>

At tc, the kernel's traffic-control layer, after the kernel has built the packet's skb, and in both directions: `cil_from_container` on each Pod's `lxc…` interface for what the Pod sends, and a program each way on the node's `eth0`. XDP runs earlier, and only on arriving packets.
</details>

**20.** `client` is deleted and started again with the same labels. It gets a new endpoint ID and a new address, but the same identity number. Why does Cilium's policy depend on that number rather than the address?

<details>
<summary>Answer</summary>

Addresses change with every restart and every new replica, and a policy written against them would have to be rewritten constantly. A security identity is a number for a set of labels, agreed by every node, so a policy decision made by identity stays the same however often the Pods behind it change. Cilium finds a packet's identity from its source address, then decides by the identity.
</details>

**21.** A NetworkPolicy lets only `app=frontend` reach `web`. On a Cilium node, `client`'s connections fail, and `iptables-save`, `nft list ruleset` and `conntrack -L` show nothing about either Pod. Where is the decision, and how do you see it?

<details>
<summary>Answer</summary>

In `web`'s policy map, read by Cilium's program on `web`'s interface: `cilium-dbg bpf policy get <endpoint>` shows it allows the host and `frontend`'s labels. Connections are tracked in Cilium's own map (`cilium-dbg bpf ct list global`), not the kernel's conntrack. With Hubble on, `hubble observe --verdict DROPPED` names `client` and `web`, their identities and the reason, `Policy denied`.
</details>

**22.** Turning Hubble on took this lesson's connections from about 8 microseconds to about 25. Which workloads pay most for it, and what does Hubble give in return?

<details>
<summary>Answer</summary>

Hubble writes events as connections open, close and change flags, not for every packet, so the price is per connection. Short connections pay it most: each of these was one SYN and one reset. In return you get a record of every flow with both ends' names and identities, the verdict and the reason, which no other tool on the node can give. And it records only while it runs: its ring holds 4,095 events per node, which a few seconds of short connections overwrote, so keeping a night needs the exporter.
</details>

**23.** Beyla reported `catalogue`'s requests with `http_route="/items/*"`, though each one had a different path. Why does it do that, and what does it cost you?

<details>
<summary>Answer</summary>

To keep the number of metric series small. Beyla guessed that the number in `/items/317` is an ID and replaced it with `*`, so 500 paths became one route. Without the guess, every item would be its own time series (Act XI 04b's cost of one label). The cost is that the metric can't tell you which item was slow or failing.
</details>

**24.** Beyla's spans for `catalogue` (on one node) and `pricing` (on the other) formed two traces until `context_propagation: all` was set. Why, and what did turning it on change about `catalogue`'s traffic?

<details>
<summary>Answer</summary>

No `traceparent` crossed the wire, because neither service writes one, so `pricing`'s Beyla had no way to know its request belonged to `catalogue`'s trace. With propagation on, Beyla writes the header into each outgoing HTTP request from inside the kernel. Each request to `pricing` grew by about 70 bytes. It works only for unencrypted HTTP; Beyla's TCP-option method survives encryption but not a proxy that opens a new connection.
</details>

**25.** Name three things the platform still can't learn about `catalogue` from Beyla, and what would have to change to get each.

<details>
<summary>Answer</summary>

Who made the request: a gateway or the app must write the user into it (Act XI 06c). Why `pricing` took 300 ms: the app must record spans inside its own code (Act XI 06b). A log line for a trace: the app must write the trace ID into its logs (Act XI 06b). Also which item, since the route hides it.
</details>

**26.** Root in an ordinary Pod runs `bpftrace` and gets `Missing CAP_BPF capability`. What is the least you can add, short of `privileged`?

<details>
<summary>Answer</summary>

Two capabilities, `BPF` (load programs and create maps) and `PERFMON` (attach them to tracing points), plus the node's `tracefs` mounted into the Pod. Root without them has the container runtime's default set, which includes neither.
</details>

**27.** Your Pod with those two capabilities is refused in another namespace with `violates PodSecurity "baseline:latest"`. Which two things in it does `baseline` object to, and why is that reasonable?

<details>
<summary>Answer</summary>

The added capabilities and the `hostPath` volume. A program loaded with `BPF` and `PERFMON` can read any process's memory on the node through probes, so `baseline` treats it as privileged. eBPF tools run only in namespaces deliberately exempted from it.
</details>

**28.** `fentry:vfs_read { @bytes = hist(args.count); }` works, and the same idea with a plain kprobe would need `arg2`. What makes the difference?

<details>
<summary>Answer</summary>

BTF, the kernel's own description of its types at `/sys/kernel/btf/vmlinux`. `fentry` uses it to name each argument of `vfs_read` and know its type, so `args.count` is the byte count. A kprobe sees only registers, so you would have to know from the source that the third one is the count.
</details>

---

↑ **[Act XII overview](README.md)** · Prev: **[The limits](06-the-limits.md)** · Next: **[Diagnose it](diagnose.md)** →
