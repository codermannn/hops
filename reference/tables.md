# Tables

Numbers, states and paths worth not looking up twice.

## TCP states

| State | Meaning | What many of them tell you |
|---|---|---|
| `LISTEN` | waiting for a connection | normal |
| `SYN-SENT` | sent SYN, waiting for SYN-ACK | the far side or a firewall is not answering |
| `SYN-RECV` | got SYN, sent SYN-ACK, waiting for ACK | a full backlog or a SYN flood |
| `ESTABLISHED` | connection open | normal |
| `FIN-WAIT-1/2` | this side closed first, waiting for the peer | the peer is slow to close |
| `CLOSE-WAIT` | peer closed, **this application has not** | a leak: the program never calls `close()` |
| `LAST-ACK` | waiting for the final ACK after closing | brief |
| `TIME-WAIT` | closed cleanly, kept briefly (about 60 s on Linux) | normal after many short connections |

## Ports

| Port | Protocol | Used for |
|---|---|---|
| 22 | TCP | SSH |
| 53 | UDP and TCP | DNS |
| 67, 68 | UDP | DHCP server, client |
| 80, 443 | TCP | HTTP, HTTPS |
| 123 | UDP | NTP |
| 179 | TCP | BGP |
| 853 | TCP | DNS over TLS |
| 2379, 2380 | TCP | etcd client, peer |
| 4789 | UDP | VXLAN (IANA standard) |
| 6443 | TCP | Kubernetes API server |
| 8472 | UDP | VXLAN as used by Flannel and the Linux default |
| 10250 | TCP | kubelet API |
| 10257, 10259 | TCP | controller-manager, scheduler (secure ports) |
| 30000–32767 | TCP, UDP | default NodePort range |
| 51820 | UDP | WireGuard (by convention) |

## ICMP

| Type | Name | Notes |
|---|---|---|
| 0 | echo reply | `ping` answer |
| 3 | destination unreachable | code 0 net, 1 host, 3 port, **4 fragmentation needed (DF set)**, 13 administratively prohibited |
| 5 | redirect | a router suggests a better next hop |
| 8 | echo request | `ping` |
| 11 | time exceeded | TTL ran out: how `traceroute` finds hops |

Blocking ICMP type 3 code 4 breaks path-MTU discovery: large transfers hang while small ones work.

## Netfilter: hooks and tables

| Packet is… | Hooks, in order |
|---|---|
| arriving for this host | `PREROUTING` → routing decision → `INPUT` |
| being forwarded | `PREROUTING` → `FORWARD` → `POSTROUTING` |
| sent by this host | `OUTPUT` → `POSTROUTING` |

At each hook the iptables tables run in this order: `raw` → `mangle` → `nat` → `filter` → `security`.

| Table | Chains | Use |
|---|---|---|
| `raw` | PREROUTING, OUTPUT | `NOTRACK`: opt out of conntrack |
| `mangle` | all five | change packet fields, set marks |
| `nat` | PREROUTING, INPUT, OUTPUT, POSTROUTING | DNAT (before routing), SNAT and MASQUERADE (after) |
| `filter` | INPUT, FORWARD, OUTPUT | accept or drop |

## Paths in `/proc`, `/sys` and `/etc`

| Path | Holds |
|---|---|
| `/proc/net/tcp`, `/proc/net/udp` | every socket (what `ss` reads) |
| `/proc/net/dev` | per-interface byte, packet and error counters |
| `/proc/net/route`, `/proc/net/arp` | routing table, ARP cache |
| `/proc/net/snmp`, `/proc/net/netstat` | protocol counters (retransmits, listen overflows) |
| `/proc/net/nf_conntrack` | tracked connections (when the module is loaded) |
| `/proc/<pid>/net/…` | the same files as seen by that process's network namespace |
| `/proc/<pid>/ns/net` | a link whose target identifies the namespace |
| `/proc/<pid>/fd/` | the process's open files and sockets |
| `/proc/sys/net/…` | tunables (the same keys as `sysctl`, dots for slashes) |
| `/sys/class/net/<dev>/` | `mtu`, `address`, `operstate`, `statistics/` |
| `/etc/resolv.conf` | resolvers and search domains |
| `/etc/hosts`, `/etc/nsswitch.conf` | local names and the lookup order |

## Sysctls that bite

| Key | Why it matters |
|---|---|
| `net.ipv4.ip_forward` | `1` lets the host route between interfaces. Nodes need it |
| `net.netfilter.nf_conntrack_max` | the table size; reaching it drops new connections |
| `net.ipv4.conf.all.rp_filter` | reverse-path filtering; drops asymmetric traffic |
| `net.bridge.bridge-nf-call-iptables` | whether bridged traffic passes through iptables (needs `br_netfilter`) |
| `net.core.somaxconn` | the cap on a listen backlog |
| `net.ipv4.ip_local_port_range` | ephemeral ports: exhaust them and outbound connects fail |

## `curl` exit codes

| Code | Meaning |
|---|---|
| 6 | could not resolve host |
| 7 | connection refused (or no route) |
| 28 | timed out |
| 35 | TLS handshake failed |
| 52 | server sent an empty reply |
| 56 | connection reset while receiving |
| 60 | certificate not trusted |

## Linux errno you will meet

| errno | Name | Typically |
|---|---|---|
| 98 | `EADDRINUSE` | the port is already bound |
| 99 | `EADDRNOTAVAIL` | binding an address this host does not own |
| 101 | `ENETUNREACH` | no route to the network |
| 104 | `ECONNRESET` | the peer sent a RST |
| 110 | `ETIMEDOUT` | no answer: dropped, not refused |
| 111 | `ECONNREFUSED` | the host answered with a RST: nothing is listening |
| 113 | `EHOSTUNREACH` | no route to the host, or ARP failed |
| 24 | `EMFILE` | the process is out of file descriptors |

**Refused versus timed out is the first fork in almost every network problem.** *Refused* means a reply came back, so the path works and the port is closed. *Timed out* means silence, so something dropped the packet.

## Kubernetes names

| Thing | Name |
|---|---|
| Service | `<svc>.<namespace>.svc.cluster.local` |
| Pod (by IP) | `<a-b-c-d>.<namespace>.pod.cluster.local` |
| Pod resolver search path | `<ns>.svc.cluster.local svc.cluster.local cluster.local`, with `ndots:5` |
