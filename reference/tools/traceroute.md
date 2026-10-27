# traceroute

Show each hop on the path to a destination.

**Mode:** read-only

## Reach for it when

- Traffic dies somewhere on the way and you want to know where.

## Examples

```bash
traceroute -n <host>         # numeric, so reverse lookups cannot stall it
traceroute -I <host>         # ICMP probes instead of UDP
traceroute -T -p 443 <host>  # TCP to a real port, to pass filters that drop UDP
```

## Flags that matter

| Flag | Means |
|---|---|
| `-n` | no name lookups |
| `-I` | ICMP probes |
| `-T -p PORT` | TCP probes to a port |
| `-m N` | maximum hops |

## Watch out

- `* * *` means no answer to the probe, not necessarily a break. Routers often rate-limit or drop probes but forward real traffic.
- The return path can differ from the outgoing path.
- If UDP probes show nothing but the service works, try `-T -p <port>`.

## See also

[`mtr`](mtr.md) · [`ping`](ping.md)
