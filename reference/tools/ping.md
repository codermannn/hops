# ping

Send ICMP echo requests: is the host reachable, and how variable is the path?

**Mode:** read-only

## Reach for it when

- First check that something answers.
- Probing the path MTU.
- Looking for packet loss or jitter.

## Examples

```bash
ping -c 4 <host>           # four probes and an RTT summary
ping -i 0.2 -c 100 <host>  # 100 quick samples to see jitter
ping -M do -s 1472 <host>  # MTU probe: 1472 + 28 header bytes = 1500, no fragmentation
ping -I <dev> <host>       # force the source interface
```

## Flags that matter

| Flag | Means |
|---|---|
| `-c N` | count |
| `-i SECS` | interval |
| `-s BYTES` | payload size |
| `-M do` | do not fragment |
| `-I` | source interface or address |

## Watch out

- No reply does not mean down. Many networks drop ICMP.
- A reply proves little about TCP or UDP: firewalls often treat them differently.
- For the MTU probe, payload plus 28 bytes of headers must equal the MTU you are testing.

## See also

[`traceroute`](traceroute.md) · [`mtr`](mtr.md) · [Reachability, path and speed cheat sheet](../cheatsheets/reachability-and-speed.md)
