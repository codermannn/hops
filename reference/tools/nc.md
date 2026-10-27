# nc

Open a TCP or UDP connection, or listen on a port. The smallest possible client and server.

**Mode:** read-only

## Reach for it when

- Is this port reachable from here?
- You need a throwaway server to test a path or firewall rule.

## Examples

```bash
nc -z -v -w 2 <host> 443  # just test the port, with a 2-second timeout
nc -l -p 9000             # listen on 9000 and print what arrives
nc 10.0.0.1 9000          # connect and type at it
nc -u <host> 53           # UDP
nc -l -p 9000 > out.bin   # receive a file; the sender redirects into nc
```

## Flags that matter

| Flag | Means |
|---|---|
| `-l` | listen |
| `-z` | scan: connect and close |
| `-v` | report the result |
| `-w SECS` | timeout |
| `-u` | UDP |

## Watch out

- There are several incompatible `nc` programs. On some, `-l` takes the port directly (`nc -l 9000`) and `-p` is rejected.
- A UDP "success" proves nothing: UDP has no handshake, so `-z` cannot tell open from filtered.
- Exit status is the answer in scripts: 0 connected, non-zero not.

## See also

[`curl`](curl.md) · [`ss`](ss.md) · [Reachability, path and speed cheat sheet](../cheatsheets/reachability-and-speed.md)
