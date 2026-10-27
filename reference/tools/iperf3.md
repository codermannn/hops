# iperf3

Measure achievable throughput between two machines.

**Mode:** read-only

## Reach for it when

- Is the link really as fast as it should be?
- Measuring loss and jitter at a fixed UDP rate.

## Examples

```bash
iperf3 -s                    # run the server side
iperf3 -c <host>             # ten seconds of TCP, one stream
iperf3 -c <host> -P 8        # eight parallel streams
iperf3 -c <host> -R          # reverse direction
iperf3 -c <host> -u -b 100M  # UDP at a fixed rate
```

## Flags that matter

| Flag | Means |
|---|---|
| `-s / -c HOST` | server / client |
| `-P N` | parallel streams |
| `-R` | reverse |
| `-u -b RATE` | UDP at RATE |
| `-t SECS` | duration |

## Watch out

- It needs a server on the far end: it measures a path, not a single host.
- One stream often cannot fill a fast link. Try `-P`.
- Test both directions. Paths are not symmetric.

## See also

[`ping`](ping.md) · [Reachability, path and speed cheat sheet](../cheatsheets/reachability-and-speed.md)
