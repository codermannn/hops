# iptables

Read and edit the classic Linux firewall and NAT rules (legacy front end; prefer `nft` for new work).

**Mode:** changes state

## Reach for it when

- You need to read the rules a host, Docker or kube-proxy has written.
- Reading NAT: why does this destination get rewritten?

## Examples

```bash
iptables -V                                                 # run this first: `nf_tables` or `legacy` are two different kernel backends
iptables -t nat -L -n -v --line-numbers                     # NAT table, numeric, with counters and rule numbers
iptables -L -n -v                                           # the filter table
iptables-save > rules.v4                                    # the whole ruleset as diffable text
iptables -t nat -A POSTROUTING -s 10.0.0.0/24 -j MASQUERADE  # the container-networking NAT rule
iptables -I INPUT 1 -p tcp --dport 22 -j ACCEPT             # insert at position 1 (-A appends)
iptables -D INPUT 1                                         # delete by line number
```

## Flags that matter

| Flag | Means |
|---|---|
| `-t TABLE` | filter (default), nat, mangle, raw, security |
| `-L -n -v` | list, numeric, with counters |
| `-A / -I / -D` | append / insert / delete |
| `-j TARGET` | ACCEPT, DROP, REJECT, DNAT, MASQUERADE… |
| `-m MODULE` | load a match (conntrack, statistic, comment…) |

## Watch out

- `iptables -L` shows only the filter table. NAT rules need `-t nat`.
- Without `-n`, every address is reverse-resolved and the command can hang.
- Rule order matters: the first terminating match wins. `-A` appends after a final DROP and never matches.
- Changes are lost on reboot unless saved. Legacy and nftables backends keep separate rulesets, so mixing them gives confusing results.
- On a Kubernetes node, kube-proxy owns the `KUBE-*` chains. Read them, do not edit them.

## In containers and Kubernetes

Service load balancing lives in the `nat` table: `iptables-save -t nat | grep <service-name>`.

## See also

[`nft`](nft.md) · [`conntrack`](conntrack.md) · [Firewall, NAT and conntrack cheat sheet](../cheatsheets/firewall-and-nat.md)
