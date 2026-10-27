# DNS, HTTP and TLS

Names, requests and certificates: where an application-level call fails.

## DNS

```bash
dig example.com                  # the full answer
dig +short example.com           # just the data
dig @1.1.1.1 example.com         # ask a specific server
dig +trace example.com           # walk from the root
dig -x 10.0.0.1                  # reverse lookup
dig SRV _https._tcp.example.com  # an SRV record
```

## HTTP

```bash
curl -v https://example.com                                 # headers and TLS summary
curl -sS -o /dev/null -w '%{http_code} %{time_total}\n' <url>  # status and time
curl -o /dev/null -s -w '%{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer}\n' <url>  # where the time goes
curl --resolve example.com:443:10.0.0.1 https://example.com  # override DNS for one request
curl --unix-socket /var/run/docker.sock http://localhost/version  # HTTP over a Unix socket
```

## TLS

```bash
openssl s_client -connect example.com:443 -servername example.com  # handshake and chain, with SNI
openssl s_client -connect <h>:443 -showcerts                # the whole chain
openssl x509 -in cert.pem -noout -dates -subject -ext subjectAltName  # validity, subject, SANs
openssl verify -CAfile ca.pem cert.pem                      # does it validate
```
