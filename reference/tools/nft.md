# nft

Read and edit nftables: one tool for the whole ruleset, IPv4 and IPv6 together.

**Mode:** changes state · live

## Reach for it when

- You need the whole firewall in one view.
- Writing new rules, or sets of addresses.

## Examples

```bash
nft list ruleset                                            # every table, chain and rule
nft -a list ruleset                                         # with handles, needed to delete one rule
nft -j list ruleset                                         # JSON
nft add table inet filter                                   # `inet` covers IPv4 and IPv6 together
nft add set inet filter bad '{ type ipv4_addr; flags interval; }'  # a typed set
nft add rule inet filter input ip saddr @bad drop           # match the whole set in one rule
nft monitor                                                 # stream ruleset changes
```

## Flags that matter

| Flag | Means |
|---|---|
| `list ruleset` | everything |
| `-a` | show handles |
| `-j` | JSON output |
| `add / delete / flush` | change rules |
| `monitor` | watch changes |

## Watch out

- `nft list ruleset` also shows rules created through `iptables-nft`, translated. That is the quickest way to see a mixed host.
- Delete a rule by handle (`-a`), not by position.
- Rules are not persistent unless written to the nftables config file.

## See also

[`iptables`](iptables.md) · [`conntrack`](conntrack.md) · [Firewall, NAT and conntrack cheat sheet](../cheatsheets/firewall-and-nat.md)
