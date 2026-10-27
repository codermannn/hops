# openssl

Inspect TLS connections and certificates, and run crypto primitives.

**Mode:** changes state

## Reach for it when

- A TLS handshake fails or a certificate is not trusted.
- You need to read a certificate or generate a key, hash or random bytes.

## Examples

```bash
openssl s_client -connect example.com:443 -servername example.com  # the handshake and chain, with SNI
openssl s_client -connect <h>:443 -showcerts                # every certificate in the chain, as PEM
openssl s_client -connect <h>:443 -tls1_2                   # test which protocol versions are accepted
openssl x509 -in cert.pem -noout -text                      # everything in a certificate
openssl x509 -in cert.pem -noout -dates -subject -ext subjectAltName  # just validity, subject and SANs
openssl verify -CAfile ca.pem cert.pem                      # does this chain validate
openssl dgst -sha256 <file>                                 # hash a file
openssl rand -hex 16                                        # random bytes
```

## Flags that matter

| Flag | Means |
|---|---|
| `s_client -connect H:P` | act as a TLS client |
| `-servername NAME` | send SNI |
| `-showcerts` | print the chain |
| `x509 -noout -text` | read a certificate |
| `verify -CAfile` | validate against a CA |

## Watch out

- Without `-servername` a server hosting many sites returns its default certificate, not yours.
- `s_client` waits for input. Add `</dev/null` in scripts.
- Check the **SAN** list, not just the subject: modern clients ignore the common name.
- `openssl verify` needs the intermediates. A leaf signed by an intermediate fails without it.

## See also

[`curl`](curl.md) · [DNS, HTTP and TLS cheat sheet](../cheatsheets/dns-http-tls.md)
