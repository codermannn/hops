# Firewall, NAT and conntrack

What rules apply to a packet, and what state the kernel keeps for it.

## Which backend

```bash
iptables -V  # `nf_tables` or `legacy`
```

## Read the rules

```bash
iptables -t nat -L -n -v --line-numbers  # NAT, with counters
iptables -L -n -v                        # filter table
iptables-save > rules.v4                 # everything, as text
nft list ruleset                         # everything nftables knows (including iptables-nft rules)
nft -a list ruleset                      # with handles
```

## Read the state

```bash
conntrack -L                           # every tracked flow
conntrack -C                           # how many (compare with nf_conntrack_max)
conntrack -S                           # insert_failed and drop counters
sysctl net.netfilter.nf_conntrack_max  # the limit
```

## Watch it live

```bash
conntrack -E         # flow events
conntrack -E -e NEW  # new flows only
nft monitor          # ruleset changes
```

## Write rules

```bash
iptables -t nat -A POSTROUTING -s 10.0.0.0/24 -j MASQUERADE  # masquerade a subnet
iptables -I INPUT 1 -p tcp --dport 22 -j ACCEPT             # insert at the top
iptables -D INPUT 1                                         # delete by number
nft add rule inet filter input ip saddr @bad drop           # drop a whole set
```
