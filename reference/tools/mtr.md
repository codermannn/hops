# mtr

Traceroute and ping combined: loss and latency per hop, continuously.

**Mode:** live

## Reach for it when

- You need per-hop loss and latency over time, for a ticket.

## Examples

```bash
mtr -n <host>            # live view, one line per hop
mtr -n -r -c 100 <host>  # a 100-cycle report for pasting
mtr -n -T -P 443 <host>  # TCP mode
```

## Flags that matter

| Flag | Means |
|---|---|
| `-n` | no name lookups |
| `-r -c N` | report mode, N cycles |
| `-T -P PORT` | TCP probes |

## Watch out

- Loss at one hop that does not continue to later hops is rate-limiting, not real loss. Only loss that persists to the end counts.
- Needs raw sockets: run as root.

## See also

[`traceroute`](traceroute.md) · [`ping`](ping.md)
