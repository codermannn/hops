# curl

Make an HTTP(S) request and show everything about it.

**Mode:** read-only

## Reach for it when

- Is the service answering, and with what status and headers?
- Where does the time go: DNS, connect, TLS or the server?

## Examples

```bash
curl -v https://example.com                                 # request and response headers, plus the TLS handshake summary
curl -sS -o /dev/null -w '%{http_code} %{time_total}\n' <url>  # just the status and total time
curl -o /dev/null -s -w '%{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer}\n' <url>  # where the time goes, stage by stage
curl --resolve example.com:443:10.0.0.1 https://example.com  # override DNS without editing /etc/hosts
curl --http3 <url>                                          # pin the protocol version (also --http2, --http1.1)
curl -k <url>                                               # skip certificate verification (and remember you did)
curl --unix-socket /var/run/docker.sock http://localhost/version  # HTTP over a Unix socket
```

## Flags that matter

| Flag | Means |
|---|---|
| `-v` | verbose |
| `-s / -S` | silent / still show errors |
| `-o FILE` | write body to FILE |
| `-w FMT` | print timings and fields |
| `-L` | follow redirects |
| `--connect-timeout / --max-time` | bound the wait |

## Watch out

- `http_proxy` and `https_proxy` environment variables silently change the path. `curl -v` shows when a proxy is used.
- `-k` hides a real certificate problem. Check with `openssl s_client` instead.
- Exit codes are diagnostic: 6 could not resolve, 7 connection refused, 28 timeout, 35 TLS handshake failure, 60 certificate not trusted.
- A `200` from a load balancer says nothing about the backend you meant to test.

## In containers and Kubernetes

From a Pod, `curl` the Service name to test DNS, the Service and the backend in one go. Then `curl` the Pod IP directly to split them.

## See also

[`dig`](dig.md) · [`openssl`](openssl.md) · [DNS, HTTP and TLS cheat sheet](../cheatsheets/dns-http-tls.md)
