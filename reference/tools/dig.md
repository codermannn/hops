# dig

Query DNS and show the full answer.

**Mode:** read-only

## Reach for it when

- A name will not resolve, or resolves to the wrong thing.
- You want to know which server answered and with what TTL.

## Examples

```bash
dig example.com                  # full answer with TTLs and sections
dig +short example.com           # just the data
dig @1.1.1.1 example.com         # ask a specific server
dig +trace example.com           # walk the delegation from the root
dig -x 10.0.0.1                  # reverse lookup
dig SRV _https._tcp.example.com  # any record type (SRV is how Kubernetes publishes ports)
dig +tcp +dnssec example.com     # force TCP and ask for DNSSEC records
```

## Flags that matter

| Flag | Means |
|---|---|
| `@SERVER` | which resolver to ask |
| `+short` | answers only |
| `+trace` | iterative from the root |
| `-x` | reverse |
| `+tcp` | use TCP |

## Watch out

- `dig` talks to a nameserver directly and skips `/etc/hosts` and `nsswitch.conf`. Applications do not. Use `getent hosts <name>` to see what an application will get.
- `dig` exits 0 even for NXDOMAIN. Read the `status:` line.
- A name can resolve differently from a Pod than from your laptop: they use different resolvers.

## In containers and Kubernetes

A Pod's resolver is set by the kubelet (`kubectl exec <pod> -- cat /etc/resolv.conf`). The `ndots:5` default makes short names try search suffixes first.

## See also

[`curl`](curl.md) · [DNS, HTTP and TLS cheat sheet](../cheatsheets/dns-http-tls.md)
