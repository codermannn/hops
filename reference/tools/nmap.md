# nmap

Scan a host or network for open ports and services.

**Mode:** read-only

## Reach for it when

- You need an outside view of what a host exposes.
- Checking a firewall or NetworkPolicy from the other side.

## Examples

```bash
nmap -sT -p- <host>        # full TCP connect scan: every connection is logged by the target
nmap -sS -p 1-1000 <host>  # half-open SYN scan (root)
nmap -sU -p 53,123 <host>  # UDP: slow and inference-based
nmap -sV <host>            # service and version detection
nmap -Pn -n <host>         # skip host discovery and DNS
```

## Flags that matter

| Flag | Means |
|---|---|
| `-sT / -sS / -sU` | connect / SYN / UDP scan |
| `-p` | ports or ranges, `-p-` for all |
| `-Pn` | treat host as up |
| `-n` | no DNS |
| `-sV` | detect versions |

## Watch out

- Only scan systems you are authorised to scan.
- `-sS` needs root; without it nmap falls back to a connect scan.
- "Filtered" means no answer, not closed: something dropped the probe.

## See also

[`ss`](ss.md) · [`nc`](nc.md)
