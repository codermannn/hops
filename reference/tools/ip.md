# ip

Show and change interfaces, addresses, routes, neighbours and routing policy.

**Mode:** changes state · live

## Reach for it when

- You need to know which address, route or interface a packet will use.
- A host cannot reach something and you suspect routing or ARP.
- You are wiring namespaces, veth pairs or bridges by hand.

## Examples

```bash
ip -br addr              # one line per interface: the form you actually read
ip route get 8.8.8.8     # the routing decision for one destination
ip route show table all  # every table, where policy routing hides
ip neigh show            # the ARP/NDP cache, with state
ip -s link show <dev>    # packet, error and drop counters
ip -n blue addr          # run inside the named namespace blue
ip -j -p link show       # JSON output, ready for jq
ip monitor               # stream every link, address, route and neighbour change
```

## Flags that matter

| Flag | Means |
|---|---|
| `-br` | brief, one line per object |
| `-n NAME` | run inside a named network namespace |
| `-j / -p` | JSON / pretty-printed JSON |
| `-s` | counters (twice for more) |
| `-4 / -6` | restrict to one address family |
| `-d` | details, such as the link kind (veth, bridge, vxlan) |

## Watch out

- Changes are lost on reboot. `ip` edits the running kernel, not a config file.
- `ip addr add` fails with *File exists* if the address is already there. `ip addr replace` is the idempotent form.
- `ip -n NAME` only sees namespaces under `/run/netns`. A container's namespace is not there: use `nsenter -t <pid> -n`.
- `ip route show` prints only the main table. If routes look right but traffic does not follow them, check `ip rule show` and `ip route show table all`.

## In containers and Kubernetes

In a Pod `ip` is usually missing. Use a debug container (`kubectl debug`) or run it on the node.

## See also

[`ss`](ss.md) · [`bridge`](bridge.md) · [`nsenter`](nsenter.md) · [Interfaces, addresses and routes cheat sheet](../cheatsheets/interfaces-and-routes.md)
