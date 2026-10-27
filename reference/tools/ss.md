# ss

List sockets, their state and owners. The modern `netstat`.

**Mode:** live

## Reach for it when

- You need to know what is listening, and which process owns it.
- A connection is slow or stuck and you want TCP internals (RTT, retransmits, buffers).
- You are counting connections by state.

## Examples

```bash
ss -tuln                                                    # TCP and UDP listeners, numeric: the first command on a strange box
ss -tanp                                                    # all TCP sockets with the owning process
ss -s                                                       # summary counts by state
ss -ti                                                      # RTT, cwnd and retransmits per socket
ss -tm                                                      # send and receive buffer usage
ss -tan state established '( dport = :443 or sport = :443 )'  # filter on state and port
ss -tan 'dst 10.0.0.0/8'                                    # filter by network
ss --cgroup -tanp                                           # which cgroup (so which container) owns each socket
```

## Flags that matter

| Flag | Means |
|---|---|
| `-t / -u / -x` | TCP / UDP / Unix sockets |
| `-l` | listening only |
| `-a` | all states |
| `-n` | no name resolution |
| `-p` | owning process (root to see all) |
| `-i / -m` | TCP internals / memory |

## Watch out

- Without `-l` or `-a` you do not see listening sockets.
- `-p` only shows processes you may inspect. Run as root to see them all.
- Many `TIME-WAIT` sockets are normal after short connections. Look at `SYN-SENT` and `SYN-RECV` piling up instead.
- `ss` filters are their own language, not `grep`: `state`, `dport`, `dst`, `and`, `or`.

## In containers and Kubernetes

Run it in the Pod's namespace (`kubectl debug`, or `nsenter -t <pid> -n` on the node) to see the Pod's own sockets.

## See also

[`lsof`](lsof.md) · [`conntrack`](conntrack.md) · [Sockets and connections cheat sheet](../cheatsheets/sockets-and-connections.md)
