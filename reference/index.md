# Reference

Find the command, the number or the explanation, fast. Every command in the cheat sheets and tool pages has been run in a lab. Press **Ctrl+K** (**⌘K** on a Mac) to search.

| I want to… | Go to |
|---|---|
| Fix a symptom ("the app can't reach the database") | [Fix a symptom](symptoms.md) |
| Copy the right command for a task | [Cheat sheets](cheatsheets/index.md) |
| Look up one tool | [Tools A–Z](tools/index.md) |
| Look up a port, TCP state, ICMP type, exit code or kernel path | [Tables](tables.md) |
| Find which kernel file or table answers a question | [Where kernel state lives](where-it-lives.md) |
| Decode a word | [Glossary](glossary.md) |
| Translate Linux commands for a Mac | [On a Mac](macos.md) |
| Understand how the tools relate | [How the tools work](how-tools-work.md) |

## The ten commands to know by heart

```bash
ss -tuln                      # what is listening
ip -br addr                   # interfaces and addresses, one line each
ip route get 8.8.8.8          # which route a packet will take
ip neigh show                 # ARP cache
dig +short example.com        # what a name resolves to
curl -v https://example.com   # one HTTP request, with headers
tcpdump -i any -nn 'tcp port 443'   # watch the packets
iptables -t nat -L -n -v      # NAT rules, with counters
conntrack -L                  # the kernel's flow table
kubectl get pods -o wide      # Pod IPs and nodes
```

## Cheat sheets

| Sheet | For |
|---|---|
| [Sockets and connections](cheatsheets/sockets-and-connections.md) | what is listening and connected |
| [Interfaces, addresses and routes](cheatsheets/interfaces-and-routes.md) | how the host sees the network |
| [Capture and read packets](cheatsheets/capture-packets.md) | `tcpdump` filters and options |
| [DNS, HTTP and TLS](cheatsheets/dns-http-tls.md) | names, requests, certificates |
| [Reachability, path and speed](cheatsheets/reachability-and-speed.md) | `ping`, `traceroute`, `mtr`, `iperf3` |
| [Firewall, NAT and conntrack](cheatsheets/firewall-and-nat.md) | rules and the state behind them |
| [Containers and namespaces](cheatsheets/containers-and-namespaces.md) | getting inside a container's network |
| [Kubernetes network debugging](cheatsheets/kubernetes-debugging.md) | from Service to node |
| [Host, services and kernel settings](cheatsheets/host-and-services.md) | `systemctl`, `journalctl`, `sysctl`, `strace` |
