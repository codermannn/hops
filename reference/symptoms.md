# Fix a symptom — you have a symptom, not a tool name

Nothing arrives labelled "this is an ARP problem". It arrives as *"the app can't reach the database"*,
and the first useful move is narrowing which of six layers is lying to you.

**The method: five questions, in the order a call happens.** A fault in an early step makes every later step look broken, so check each only once the one before is known to be good.

| # | Question | Look at |
|---|---|---|
| 1 | Does the name resolve? | `/etc/resolv.conf`, `dig` |
| 2 | Is there a route? | `ip route get <ip>` |
| 3 | Is it rewritten or dropped? | `iptables-save`, `nft list ruleset`, EndpointSlices, NetworkPolicy |
| 4 | Does TCP connect? | `tcpdump`: SYN, SYN-ACK or RST |
| 5 | Is the app listening, and where? | `ss -tlnp` |

This page is a router for those steps. Each row below is
*symptom → the instrument that either confirms or eliminates a cause*, with the kernel file that settles
it when a tool and your expectation disagree.

The blocks below run in the same order as **[the ten stations on the map](where-it-lives.md)** — name
resolution, the socket, the route, the firewall, conntrack, the neighbour cache, the device, the tap, then
the two blocks (namespaces, and the control plane itself) that sit outside a single packet's path
entirely. If a symptom doesn't obviously map to a station yet, the map is the page that makes it obvious;
this one assumes you already know which station you're checking and just want the command.

---

## "Nothing resolves"

*[Station 0 — names](where-it-lives.md#station-0--names-the-one-station-thats-not-in-the-kernel)*
| Ask | Reach for | The file that settles it |
|---|---|---|
| Is the resolver config what I think? | `cat /etc/resolv.conf` | it *is* the file — check `search` and `ndots` (how many dots a name needs before it is tried as-is, rather than having each `search` domain appended first), not just `nameserver` |
| Does the nameserver answer at all? | `dig @<nameserver> <name>` | — |
| Does DNS answer but the app still fail? | `getent hosts <name>` | `/etc/nsswitch.conf` — `dig` skips NSS, applications don't |
| In a cluster: is it the *cluster* resolver? | `kubectl -n kube-system get pods -l k8s-app=kube-dns` | the Pod's own `/etc/resolv.conf`, which the kubelet wrote |

**The trap:** `dig` succeeding proves the nameserver works. It does not prove *the application* will
resolve. An application calls `getaddrinfo()`, which goes through the Name Service Switch (NSS) —
`/etc/nsswitch.conf` decides which sources are consulted and in what order, and `/etc/hosts` is usually
first. `dig` skips all of it and talks to the nameserver directly. `getent hosts` is the tool that
resolves the way the application does.

---

## "It works by IP but not by name"

*[Station 0 — names](where-it-lives.md#station-0--names-the-one-station-thats-not-in-the-kernel)*
You have already proved routing and filtering are fine, so this is resolution only — go to the block
above. The one addition: check whether something *else* is answering. `/etc/hosts` beats DNS, and a
stale entry there survives every DNS fix you make.

---

## "Which process owns this socket / this port?"

*[Stations 1–2 — the fd table, the socket](where-it-lives.md#station-1--the-fd-table-is-this-even-a-socket)*
| Ask | Reach for |
|---|---|
| What is listening, and whose is it? | `ss -tlnp` |
| Full join across every process | `lsof -i :<port>` |
| No tools available at all | the inode in `/proc/net/tcp`, then `ls -l /proc/*/fd 2>/dev/null \| grep <inode>` |

That last row is the one worth having done once by hand: it is what every tool in the first two rows is
doing for you.

---

## "Packets leave and never come back"

*[Stations 3, 6 — the route decision, the neighbour table](where-it-lives.md#station-3--the-route-decision-which-door-and-which-key)*
| Ask | Reach for | The file |
|---|---|---|
| Where does the kernel think this destination lives? | `ip route get <dst>` | `/proc/net/route` — and note `ip route get` gives you the *decision*, not the table |
| Does the next hop resolve at layer 2? | `ip neigh show` | `/proc/net/arp` — `FAILED` or `INCOMPLETE` is your answer |
| Is the wire itself working? | `arping <next-hop>` | proves L2 with IP entirely out of the picture |
| Is the return path different from the outbound one? | `tcpdump` on both ends at once | asymmetric routing is the classic cause of "half works" |

---

## "The connection just hangs"

*[Stations 2–5 — the socket through conntrack](where-it-lives.md#station-2--the-socket-bound-connected-or-lying-there-half-open)*
Hanging and refusing are different failures, and separating them is the highest-value first move.

| Ask | Reach for | Reading |
|---|---|---|
| Refused, or hanging? | `curl -v` or `nc -v <host> <port>` | **refused** = something answered with RST → a listener is missing or the port is wrong. **hangs** = nothing answered → a packet is being dropped silently |
| Is my SYN even leaving? | `tcpdump -ni any "tcp port <p> and tcp[tcpflags] & tcp-syn != 0"` | SYN out with no SYN-ACK back = drop on the path or at the far end |
| What does my side think the socket is doing? | `ss -tanp` | stuck in `SYN-SENT` confirms nothing came back |
| Is a rule dropping it? | `iptables-save` (then read, don't guess) | — |
| Is the flow being tracked, and as what? | `conntrack -E` while you retry | `/proc/net/nf_conntrack` |

**A silent drop is almost always a filter or a route.** A refusal is almost always the application.

---

## "Small requests work, large ones hang"

*[Station 7 — the device](where-it-lives.md#station-7--the-device-the-queue-and-the-mtu)*
This is MTU, nearly every time, and it is worth its own entry because nothing about the symptom says so.

| Ask | Reach for |
|---|---|
| What is the MTU on each hop I control? | `ip link show` / `cat /sys/class/net/<dev>/mtu` |
| Does it break at a specific size? | `ping -M do -s <bytes> <host>` — walk the size up until it fails |
| Is ICMP "fragmentation needed" being dropped? | `tcpdump -ni any icmp` — if it is, path MTU discovery is blind and this hangs forever |

The overlay case is the common one: a VXLAN or WireGuard header eats bytes, so the effective MTU inside
a tunnel is lower than the interface claims.

---

## "`tcpdump` shows the wrong address, and I think my cluster is broken"

*[Station 8 — the tap point](where-it-lives.md#station-8--the-tap-point-what-you-see-depends-on-where-you-stand)*
Worth its own entry, because the usual mental model ("the process is not there, so the cause is not there") predicts the opposite and the
confusion is total.

If the cluster runs an eBPF datapath that replaces `kube-proxy` — Cilium in kube-proxy-free mode is the
common case — Service-to-backend translation happens in **socket-level load balancing**: a cgroup-BPF
program hooked onto `connect()`, `sendmsg()` and `recvmsg()`. The address is rewritten *inside the
syscall*, before a packet has been built.

So `tcpdump` on the Pod's veth shows the **backend Pod IP**, never the Service IP. Nothing is wrong. The
Service IP existed only for the duration of a `connect()` call, and packet capture is downstream of
that. No netfilter-based datapath behaves this way, which is exactly why this catches people.

| Ask | Reach for |
|---|---|
| Is there an eBPF datapath at all? | `bpftool net show`, and `bpftool cgroup tree` for the socket hooks |
| Is a Service being translated, and to what? | the datapath's own tooling — `cilium-dbg service list`, then `cilium-dbg monitor -v` |
| Where in the kernel did a packet actually go or die? | `pwru` or `retis` — both trace arbitrary kernel functions, which `tcpdump` structurally cannot |

The general rule: **`tcpdump` taps `AF_PACKET` on a device.** It can tell you what
crossed that point and nothing about what happened before or after — including where in the stack a
packet was dropped. Every tool in the third row exists to close that gap.

---

## "It works from the node but not from the Pod"

*[The namespace overlay](where-it-lives.md#the-overlay-every-container-adds-stations-27-exist-once-per-namespace)*
The single most useful framing: **a Pod is a network namespace.** Almost every instance of this is a
question about which namespace you are standing in.

| Ask | Reach for |
|---|---|
| Am I even in a different namespace? | compare `readlink /proc/self/ns/net` on both sides — same inode means same network |
| What does the Pod's own stack look like? | `kubectl exec` then `ip addr`, `ip route`, `cat /etc/resolv.conf` |
| Is it policy rather than plumbing? | `kubectl get networkpolicy -A` — and remember a namespace with any ingress policy denies everything not matched |
| Is the Service's backend list actually populated? | `kubectl get endpointslices -l kubernetes.io/service-name=<svc>` — empty means the selector matches nothing |
| Is `kube-proxy` programming what I expect? | `iptables-save \| grep <clusterIP>` on the node |
| …and if this cluster inherited IPVS mode? | `ipvsadm -L -n` for the services and their real servers, `ipvsadm -l -n -c` for which client is pinned to which backend — or `cat /proc/net/ip_vs_conn`, the same table as a file |

**The trap:** a ClusterIP answers from nowhere. It is not a host, nothing listens on it, and pinging it
proves nothing at all — it exists only as a rewrite rule.

---

## "It's slow, but nothing is broken"

*[Stations 5, 7 — mostly off the model](where-it-lives.md#station-5--conntrack-the-kernels-memory-of-what-it-already-decided)*
The hardest class, because every binary check passes. This is where the common toolset thins out.

| Ask | Reach for |
|---|---|
| Is TCP retransmitting? | `ss -ti` — read `retrans`, `rtt`, `cwnd` |
| How often, machine-wide? | `nstat` — retransmits and listen overflows as deltas |
| Is loss on one hop or all of them? | `mtr` |
| Is the NIC dropping before the stack sees it? | `ethtool -S <dev>` |
| Is the conntrack table full? | `cat /proc/sys/net/netfilter/nf_conntrack_{count,max}` |
| Is it the application, not the network? | `strace -c`, or `bpftrace` on a live box |
| Is a queueing discipline on this device the thing hurting me? | `tc -s qdisc show dev <dev>` — read `dropped` and `overlimits` |
| Can I *reproduce* what the customer is seeing? | `tc qdisc add dev <dev> root netem delay 100ms 20ms` — also `loss 5%`, `reorder 25% 50%`, `duplicate 1%` — and `tc qdisc del dev <dev> root` to undo it |

**Learn the `del` before the `add`.** `netem` is the one instrument here that makes things worse on
purpose, and it is the only common way to reproduce a bad network — eBPF has no
equivalent, because `netem` is a qdisc and eBPF replaced `tc`'s *classifier*, not its queues. Type it on
a device you can afford to lose, and know how to take it off before you put it on.

`nf_conntrack_count` approaching `nf_conntrack_max` is worth checking early: the failure it produces is
intermittent, load-dependent, and looks exactly like a flaky network.

---

## "The cluster itself is broken"

*off the model — this is a different machine’s station 4 (the API server’s own fd/socket/process), not a packet-path question at all*
When `kubectl` is the thing that stopped working, everything above is unreachable and the order inverts —
you drop to the node.

| Ask | Reach for |
|---|---|
| Is the API server's container even running? | `crictl ps -a` on the control-plane node |
| Why did it exit? | `crictl logs <id>` |
| Is its manifest valid? | `cat /etc/kubernetes/manifests/kube-apiserver.yaml` — the kubelet reads this file directly, no API needed |
| Is etcd alive? | `etcdctl endpoint health` with the PKI paths from `/etc/kubernetes/pki/etcd/` |

---

Next: **[the map](where-it-lives.md)** — if a symptom above didn't obviously name a station, this is the page
that makes the connection explicit.
