# How the tools work

A tool can only know what the kernel interface it uses will tell it. Tools that share an interface share a command grammar, share a blind spot, and are often interchangeable. Tools on different interfaces are not, however similar their output looks. Knowing the interface also tells you what a tool can never show.

| Interface | What `strace` shows | Tools | What only it gives you |
|---|---|---|---|
| `netlink` | `socket(AF_NETLINK, …)` | `ip`, `ss`, `bridge`, `conntrack`, `nft`, `ethtool` | configured and tracked kernel state |
| `procfs` | `open()` on `/proc` or `/sys` | `lsof`, `sysctl`, `cat` | anything the kernel exports as a file |
| `socket` | `socket(AF_INET, …)` | `nc`, `curl`, `dig`, `ping`, `openssl`, `iperf3` | whether something answers at all |
| `packet` | `socket(AF_PACKET, …)` | `tcpdump`, `mtr`, `traceroute`, `nmap` | what actually crossed a link |
| `probe` | `ptrace`, `bpf(2)`, `perf_event_open` | `strace`, `bpftrace` | which kernel function ran or dropped a packet |
| `nsapi` | `setns`, `unshare`, `clone` | `nsenter`, `ip netns` | a way into a namespace |
| `httpapi` | HTTPS or gRPC to a daemon | `kubectl`, `docker`, `crictl`, `helm`, `etcdctl` | the intent a control plane holds (not what the kernel did) |
| `local` | none: files or bytes you already have | `jq`, `openssl` (crypto) | reshaping another tool's output |

**Per-interface grammar:** [netlink](under-the-hood/netlink.md) · [procfs](under-the-hood/procfs.md) · [socket](under-the-hood/socket.md) · [packet](under-the-hood/packet.md) · [naming and filter grammar](under-the-hood/grammar.md).

**Where each station lives in the kernel:** [Where kernel state lives](where-it-lives.md).

**Same binary, two interfaces.** Some tools change interface with the flags. `nmap -sS` uses raw packets, `nmap -sT` an ordinary `connect()`. `iptables` is a netlink client on the nf_tables backend and a `setsockopt` client on the legacy one (`iptables -V` tells you which). `openssl s_client` is a socket client; `openssl dgst` is pure computation.
