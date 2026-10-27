# Act IV — Test yourself

> Do this **after** working through all the lessons in [the act overview](README.md). Answer each one out loud or on paper *before* you open its answer — the attempt is what makes it stick, far more than re-reading. A wrong attempt followed by the right answer beats a confident skim every time.

> **Question 1 —** What single number distinguishes one network namespace from another, where does it live, and why does sharing it mean two processes share a network?

<details>
<summary>Answer</summary>

The **inode number** of the `net:` file at `/proc/self/ns/net`. Two processes are in the same network namespace if and only if that symlink points at the same inode — same inode means the same interfaces, routes, iptables, socket table, and the same `127.0.0.1`; a different inode means they're as isolated as two separate machines.

</details>

> **Question 2 —** What is a veth pair, why does it always come in twos, and which single command — when you build one by hand — quietly installs the route that makes the first ping succeed?

<details>
<summary>Answer</summary>

A veth pair is two virtual interfaces permanently bonded like the two plugs of a patch cable — whatever goes in one end comes out the other. It comes in twos because a cable needs two ends, one for each namespace it joins. The command that installs the route is `ip addr add` — assigning an address to an interface tells the kernel the whole subnet is directly reachable out that device, which silently creates the directly-connected route (not any `ip route` command).

</details>

> **Question 3 —** What is the difference between a Linux bridge and a veth pair, and at which layer does each operate?

<details>
<summary>Answer</summary>

A veth pair is a point-to-point wire with exactly two ends; a bridge is a software Ethernet switch you plug many veth ends into, which learns MAC addresses and forwards frames port-to-port. Both operate at Layer 2 (frames, MACs), beneath IP routing — but the bridge does the many-port switching the bare veth cannot.

</details>

> **Question 4 —** Where in the netfilter hooks does DNAT happen versus SNAT, and why must each sit where it does relative to the routing decision? What does conntrack do that makes the whole NAT round-trip work?

<details>
<summary>Answer</summary>

**DNAT** rewrites the destination in **PREROUTING**, before the routing decision, so the rewritten destination is what routing actually chooses a path for. **SNAT** rewrites the source in **POSTROUTING**, after the path is chosen, on the way out. **conntrack** remembers each translated connection's mapping, so when the reply comes back the kernel can reverse the translation and deliver it to the original private address — without it, NAT could rewrite outgoing packets but never untangle the replies.

</details>

> **Question 5 —** Why does VXLAN add roughly 50 bytes to every packet, and what does paying that tax buy you?

<details>
<summary>Answer</summary>

The wrapping adds 20 bytes outer IP + 8 bytes UDP + 8 bytes VXLAN header + 14 bytes inner Ethernet = 50 bytes per packet. That tax buys portability: the Pod packet is hidden inside an outer packet addressed to real node IPs, so the physical network — which has never heard of pod CIDR addresses — can route it normally, letting Pods on different nodes talk without teaching the underlying network anything about Pod IPs. It is also why a tunnel built on a 1500-byte wire comes up with an MTU of 1450: the kernel subtracts the tax for you.

</details>

> **Question 6 —** A namespace and a cgroup both isolate a container. Which question does each one answer, which file would you read to find a container's memory ceiling, and why does `free` inside that container disagree with it?

<details>
<summary>Answer</summary>

A namespace answers **what can this process see** (its own interfaces, routes, socket table, `127.0.0.1` — identified by the inode of `/proc/self/ns/net`). A cgroup answers **how much can it use** — the ceiling lives in `/sys/fs/cgroup/memory.max`, with current usage in `memory.current` and the OOM-kill count in `memory.events`. `free` disagrees because it reads `/proc/meminfo`, which reports the whole machine and is not namespaced at all: the container sees the host's RAM and none of its own limit. Symptom-wise, a namespace fault looks like "it cannot reach it"; a cgroup fault looks like "it was killed" or "it is inexplicably slow."

</details>

> **Question 7 —** `config.json`'s `linux.namespaces` array lists five namespace types — which is not how many the kernel has. If you started a container with bare `runc` and then ran `docker ps`, would Docker's list include it — and what does your answer say about where a container's identity actually lives?

<details>
<summary>Answer</summary>

No. `docker ps` reads Docker's own bookkeeping, not the kernel. A container `runc` starts directly is a real, live network namespace with a real inode and a real cgroup — the kernel holds it whether or not any tool is watching. Identity lives in the kernel object, not in any daemon's tracking of it.

</details>

> **Question 7b —** You are on a machine running a dozen containers. `ip netns list` prints nothing and exits `0`. Say what that empty output is a claim about, what `ip netns add` creates that no container runtime does, and which handle `nsenter` uses instead — including the one way *that* handle fails where a name would not.

<details>
<summary>Answer</summary>

It is a claim about the contents of `/var/run/netns/`, and nothing more. `ip netns add` creates a **bind mount** of a namespace onto a file in that directory — that file *is* the name — and `runc`, `docker`, `containerd` and the kubelet create none, so `ip netns` is blind to every container on the box and reports that as an empty list, which is the correct way to list nothing.

`nsenter -t <pid>` addresses the namespace through **a process that is in it**, read from `/proc/<pid>/ns/`, which the kernel maintains for every process whether or not anyone named anything. A container always has a PID, so the handle always exists.

Where the PID fails: a container that is restarting has no *stable* process, so the PID can die between finding it and using it. The two handles fail in opposite directions — a name outlives the namespace (and can end up pointing at a reused PID, which will silently run your command somewhere else entirely), and a PID can vanish before you use it.

</details>

> **Question 7c —** A process reports `id -u` of 0, `/proc/<pid>/status` read from outside says `Uid: 1000`, and `CapEff` shows all 41 capabilities set — and it cannot create a file in `/etc`. Reconcile all four facts from one file, and say why `chown 5000:5000` on a file it *does* own fails with `EINVAL` rather than `EPERM`.

<details>
<summary>Answer</summary>

`/proc/<pid>/uid_map`, reading `0 1000 1` — `<inside> <outside> <range>`. The process is in a user namespace where inside-0 is outside-1000. `id -u` reads the map and truthfully says 0; you reading `status` from outside truthfully see 1000. Nothing is lying; the two answers are about different namespaces.

The capabilities are real and buy nothing here, because a capability is permission to *attempt* an operation and the operation is still checked against the map. `/etc` is owned by host UID 0, which is not in this process's map, so there is no privilege that reaches it. A plain container's map is `0 0 4294967295` — the identity map — which is why container root there *is* host root.

`EINVAL` rather than `EPERM` because 5000 is not in the map at all: the kernel is not refusing a permitted-in-principle operation, it has no way to *express* that UID inside this namespace. Forbidden and unnameable are different answers, and only the second one cannot be argued with.

</details>

> **Question 8 —** `ctr run` has an optional `--sandbox` flag. `crictl` has a whole separate verb family — `runp`, `pods`, `rmp`, `stopp` — that `ctr` lacks entirely. What does a `RunPodSandbox` call set up that a plain `ctr run`/`runc run` never does, and how did the CNI error prove it rather than just assert it?

<details>
<summary>Answer</summary>

`RunPodSandbox` sets up the Pod's **network** as part of creating the sandbox itself, before any application container exists inside it — which is why the container's own IP is really the sandbox's IP, shared by everything that joins it later. The CNI failure (`cni plugin not initialized`) proved this rather than just asserting it: the call failed *at the network-setup step*, before it ever got as far as pulling an image or creating a container. CRI makes the sandbox a first-class object with its own lifecycle; `ctr`'s bolted-on `--sandbox` flag has no equivalent lifecycle commands at all.

</details>

> **Question 9 —** A Dockerfile writes a secret in one `RUN` and deletes it with `rm` in the next. What does the deleting layer actually contain, what does the layer before it still contain, and why can the running container's own filesystem never be evidence that the secret is gone from the image?

<details>
<summary>Answer</summary>

The deleting layer contains a **whiteout marker** (`.wh.secret.txt`) — a note that says "hide this name," not a removal. The layer before it still contains the secret's real bytes, unpacked straight out of the raw layer tarball. The running container's filesystem can never be evidence either way because overlay always shows the *merged* view — the whiteout hides the file at runtime by design, on every container started from the image, which is exactly why the secret is still there for anyone who pulls the image and reads the layers instead of running them.

</details>

> **Question 10 —** You set `iptables -P INPUT DROP` on a working host and add one `ACCEPT` for the port you publish. Name the two entire classes of traffic you have just destroyed that have nothing to do with anyone knocking at your door — and then give the single rule that restores the larger of the two, without naming a port number in it.

<details>
<summary>Answer</summary>

**Loopback** and **every reply to everything this host asks for**. `INPUT` means "the routing decision said this packet is for me," and both of those satisfy it: `127.0.0.1` never touches a wire but still traverses netfilter, so every process on the box is cut off from every other process; and the answer to a DNS query or an HTTP request arrives inbound, matches nothing, and dies at the policy — so the host fails at *name resolution*, two layers away from the actual fault.

The rule that fixes the second is `-m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT`. It names no port because it does not match on the packet at all: it asks the conntrack table whether this flow is one the kernel has already seen. That is precisely what "stateful" means — and the table it consults exists only because NAT needed a memory. (Loopback needs its own rule, `-i lo -j ACCEPT`, because the *first* packet of a local connection is `NEW`, not `ESTABLISHED`.)

</details>

> **Question 11 —** Two containers behind the same `MASQUERADE` both open a connection to `1.1.1.1:443`, and each kernel independently picks source port 41000. What does the host do about it, what is the hard ceiling on how many times it can do it, and why does a service that opens a fresh connection per request hit that ceiling far sooner than its concurrency number suggests?

<details>
<summary>Answer</summary>

It **rewrites the source port** as well as the source address — it prefers to keep the original port, and reallocates only when the resulting tuple would collide with a row already in the table. So the second container's packets leave with a port number no process anywhere ever chose.

The ceiling comes from counting the free fields in the demultiplexing key. Protocol, source address (pinned to the host — that is the point of NAT), destination address and destination port are all fixed, so the *only* field left to vary is the 16-bit source port: at most 65,535 simultaneous flows per NAT address per destination endpoint.

Churn beats concurrency because a conntrack row outlives its connection — a `TIME_WAIT` row holds its port reservation for minutes after the conversation ends. So the real limit is "connections *started* in the last couple of minutes," not "connections open now." And when allocation collides under load, the losing insertion is a **dropped SYN**, which the client retransmits about a second later: the one-second latency tail with nothing in any application log.

</details>

> **Question 12 —** A `REDIRECT` rule hands your proxy a connection the client addressed to `example.com`. `getsockname()` on the accepted socket returns your own proxy's address. Where did the original destination go, why is that the only place it could be, and what single kernel setting would make it unrecoverable?

<details>
<summary>Answer</summary>

It is in the **conntrack row** for the flow, and `getsockopt(SOL_IP, SO_ORIGINAL_DST)` reads it back out. It has to be there, because `REDIRECT` is a form of DNAT and a translation the kernel does not record is a translation it cannot reverse — the replies to this connection have to be un-rewritten on the way back, so the pre-rewrite destination is load-bearing state, not a courtesy.

`getsockname()` cannot help because the `nat` table runs *before* the packet is delivered to any socket: everything a socket can tell you about itself is downstream of the rewrite. This is conntrack's third role — a NAT ledger, then a firewall oracle, and here an **API** queried from userspace.

The setting that destroys it is `-j NOTRACK` in the **`raw`** table for that flow. `raw` runs before connection tracking, which is the only place a decision about tracking can be made; an untracked flow has no row, so `SO_ORIGINAL_DST` has nothing to read and fails with `Protocol not available`. It is also, incidentally, the whole mechanism a sidecar mesh runs on: `REDIRECT` rules written into a Pod's network namespace, plus one `getsockopt`.

</details>

---

← Back to **[Act IV overview](README.md)** · Next: **[Diagnose it →](diagnose.md)** (apply it under fire), then **[Act V →](../act-05-kubernetes/README.md)**
