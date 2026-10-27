# Tools A–Z

The tools worth knowing by heart. Each page is one screen: when to reach for it, the commands that matter, and what trips people up.

## Interfaces, addresses and routes

| Tool | What it does | Mode |
|---|---|---|
| [`bridge`](bridge.md) | Inspect a software bridge: learned MACs, port state and VLAN filtering. | changes state · live |
| [`ethtool`](ethtool.md) | Read and set what the NIC itself reports: link speed, offloads, rings and hardware counters. | changes state |
| [`ip`](ip.md) | Show and change interfaces, addresses, routes, neighbours and routing policy. | changes state · live |

## Sockets and connections

| Tool | What it does | Mode |
|---|---|---|
| [`lsof`](lsof.md) | Join a network connection back to the process and file descriptor that owns it. | read-only |
| [`nc`](nc.md) | Open a TCP or UDP connection, or listen on a port. The smallest possible client and server. | read-only |
| [`ss`](ss.md) | List sockets, their state and owners. The modern `netstat`. | live |

## Packets and scanning

| Tool | What it does | Mode |
|---|---|---|
| [`nmap`](nmap.md) | Scan a host or network for open ports and services. | read-only |
| [`tcpdump`](tcpdump.md) | Capture packets on an interface and print or save them. | live |

## Reachability, path and speed

| Tool | What it does | Mode |
|---|---|---|
| [`iperf3`](iperf3.md) | Measure achievable throughput between two machines. | read-only |
| [`mtr`](mtr.md) | Traceroute and ping combined: loss and latency per hop, continuously. | live |
| [`ping`](ping.md) | Send ICMP echo requests: is the host reachable, and how variable is the path? | read-only |
| [`traceroute`](traceroute.md) | Show each hop on the path to a destination. | read-only |

## DNS, HTTP and TLS

| Tool | What it does | Mode |
|---|---|---|
| [`curl`](curl.md) | Make an HTTP(S) request and show everything about it. | read-only |
| [`dig`](dig.md) | Query DNS and show the full answer. | read-only |
| [`openssl`](openssl.md) | Inspect TLS connections and certificates, and run crypto primitives. | changes state |

## Firewall, NAT and conntrack

| Tool | What it does | Mode |
|---|---|---|
| [`conntrack`](conntrack.md) | Read and edit the kernel's connection-tracking table: the state behind NAT and stateful firewalling. | changes state · live |
| [`iptables`](iptables.md) | Read and edit the classic Linux firewall and NAT rules (legacy front end; prefer `nft` for new work). | changes state |
| [`nft`](nft.md) | Read and edit nftables: one tool for the whole ruleset, IPv4 and IPv6 together. | changes state · live |

## Host, processes and services

| Tool | What it does | Mode |
|---|---|---|
| [`journalctl`](journalctl.md) | Read the systemd journal: the logs of services and the kernel. | read-only |
| [`jq`](jq.md) | Query and reshape JSON on the command line. | read-only |
| [`nsenter`](nsenter.md) | Run a command inside another process's namespaces. | changes state |
| [`strace`](strace.md) | Trace the system calls a process makes. | live |
| [`sysctl`](sysctl.md) | Read and set kernel tunables. Every key is a path under `/proc/sys`. | changes state |
| [`systemctl`](systemctl.md) | Inspect and control systemd services. | changes state |

## Containers and Kubernetes

| Tool | What it does | Mode |
|---|---|---|
| [`crictl`](crictl.md) | Talk to the container runtime on a node, with no API server involved. | changes state |
| [`docker`](docker.md) | Build and run containers; inspect their networks and processes. | changes state · live |
| [`etcdctl`](etcdctl.md) | Read and back up etcd, the key-value store behind every Kubernetes object. | changes state · live |
| [`helm`](helm.md) | Render, install and roll back Kubernetes packages (charts). | changes state |
| [`kind`](kind.md) | Run a local multi-node Kubernetes cluster where each node is a Docker container. | changes state |
| [`kubectl`](kubectl.md) | Talk to the Kubernetes API: read, change and debug cluster objects. | changes state · live |

## All tools, alphabetically

[`bridge`](bridge.md) · [`conntrack`](conntrack.md) · [`crictl`](crictl.md) · [`curl`](curl.md) · [`dig`](dig.md) · [`docker`](docker.md) · [`etcdctl`](etcdctl.md) · [`ethtool`](ethtool.md) · [`helm`](helm.md) · [`ip`](ip.md) · [`iperf3`](iperf3.md) · [`iptables`](iptables.md) · [`journalctl`](journalctl.md) · [`jq`](jq.md) · [`kind`](kind.md) · [`kubectl`](kubectl.md) · [`lsof`](lsof.md) · [`mtr`](mtr.md) · [`nc`](nc.md) · [`nft`](nft.md) · [`nmap`](nmap.md) · [`nsenter`](nsenter.md) · [`openssl`](openssl.md) · [`ping`](ping.md) · [`ss`](ss.md) · [`strace`](strace.md) · [`sysctl`](sysctl.md) · [`systemctl`](systemctl.md) · [`tcpdump`](tcpdump.md) · [`traceroute`](traceroute.md)
