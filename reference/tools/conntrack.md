# conntrack

Read and edit the kernel's connection-tracking table: the state behind NAT and stateful firewalling.

**Mode:** changes state · live

## Reach for it when

- NAT or a stateful rule behaves strangely.
- Connections drop under load and you suspect a full table.
- You want to watch NAT translations being created.

## Examples

```bash
conntrack -L                     # every tracked flow, original and reply tuple
conntrack -L -p tcp --dport 443  # filtered
conntrack -C                     # the count: compare with nf_conntrack_max
conntrack -E                     # stream NEW, UPDATE and DESTROY events
conntrack -E -e NEW              # only new flows
conntrack -S                     # per-CPU stats: watch insert_failed and drop
conntrack -D -p tcp --dport 443  # delete matching entries
```

## Flags that matter

| Flag | Means |
|---|---|
| `-L` | list |
| `-E` | event stream |
| `-C` | count |
| `-S` | statistics |
| `-D / -F` | delete / flush |

## Watch out

- A full table drops new connections. The kernel log says `nf_conntrack: table full, dropping packet`. Compare `conntrack -C` with `sysctl net.netfilter.nf_conntrack_max`.
- `-F` flushes everything and breaks live NATed connections.
- Each entry shows two tuples: what the sender sent and what the reply must look like. NAT is the difference between them.

## In containers and Kubernetes

kube-proxy and most CNIs rely on conntrack. Run it on the node, not in the Pod.

## See also

[`iptables`](iptables.md) · [`nft`](nft.md) · [`sysctl`](sysctl.md) · [Firewall, NAT and conntrack cheat sheet](../cheatsheets/firewall-and-nat.md)
