# What the wire still tells you

Lesson 06c could read the caller's token because the request reached the gateway in plain text. Most real traffic is encrypted, and some of it you will never decrypt, because it goes to somebody else's server.

Here is the situation. `payments` calls an outside card provider over HTTPS. Some charges take three seconds longer than they should, and the provider's support asks, "Are you sure it's us?" The team runs `tcpdump`, sees nothing but `Application Data`, and concludes there is nothing to see. That conclusion is wrong, and this lesson measures how wrong.

> **Predict first —** commit to an answer for each.
> **(a)** From a capture of one HTTPS call, which of these can you read: the provider's host name, the path (`/charge`), the response code, the provider's certificate?
> **(b)** Without decrypting anything, can you tell whether the three seconds were spent in the network, in the TLS handshake, or waiting for the provider's answer?
> **(c)** What would you need, and from whom, to read the path and the response code?

### The map: where the plain text exists

Encryption happens inside the program, in its TLS library, just before the bytes are written to the socket (Act VIII 06). So the plain text exists for a moment in one place, and every way of seeing it comes down to where you stand:

```
 payments' memory ──► TLS library ──► kernel socket ──► wire ──► provider
 plain text           encrypts here   ciphertext        ciphertext
```

| Where you stand | What you can see | What you need | Where |
|---|---|---|---|
| On the wire | addresses, ports, host name, sizes, timing | a place on the path | this lesson |
| At the client, with its key log | everything | the client to write its keys out | this lesson |
| At the end that decrypts (a gateway or sidecar) | everything | to *be* that end | lesson 06e |
| Inside the process, before encryption | everything | root on the node | [Act XII 02b](../act-12-ebpf/02b-reading-it-before-it-is-encrypted.md) |

There is a fifth place, in the middle, which is how company firewalls inspect TLS. It has a catch, covered near the end. Start on the wire, because that's where you always are.

### The bench

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act11.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
mkdir -p wire && cd wire
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse, so the commands work a second time.) Lines that only say an object was `created` are left out of the outputs below.

The provider is a small HTTPS server that takes three seconds on `/charge`. Give it a certificate for the name `card-provider`, and give `payments` that same certificate as the one it trusts. The provider listens on 8443, a port an unprivileged program may open, and its Service answers on 443, the usual HTTPS port, so that `curl` needs no port number. (`payments` runs `nicolaka/netshoot`, which has `curl`, `tcpdump` and `tshark`, the command-line version of Wireshark.)

```bash
# [mac]
cat >| provider.py <<'EOF'
import http.server, ssl, time

class Provider(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"            # keep the connection open; the client closes it
    def do_GET(self):
        if self.path.startswith("/charge"):
            time.sleep(3)                    # the provider is slow on this one path
        self.send_response(200); self.send_header("Content-Length", "9"); self.end_headers()
        self.wfile.write(b"approved\n")
    def log_message(self, *a): pass

server = http.server.HTTPServer(("0.0.0.0", 8443), Provider)
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain("/certs/tls.crt", "/certs/tls.key")
server.socket = ctx.wrap_socket(server.socket, server_side=True)
server.serve_forever()
EOF
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj "/CN=card-provider" \
  -addext "subjectAltName=DNS:card-provider" -keyout tls.key -out tls.crt 2>/dev/null
kubectl create secret tls card-provider --cert=tls.crt --key=tls.key
kubectl create configmap provider --from-file=provider.py
kubectl apply -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata: {name: card-provider, labels: {app: card-provider}}
spec:
  containers:
  - name: c
    image: python:3.12-slim
    command: ["python3", "/app/provider.py"]
    volumeMounts: [{name: app, mountPath: /app}, {name: certs, mountPath: /certs}]
  volumes:
  - {name: app, configMap: {name: provider}}
  - {name: certs, secret: {secretName: card-provider}}
---
apiVersion: v1
kind: Service
metadata: {name: card-provider}
spec:
  selector: {app: card-provider}
  ports: [{port: 443, targetPort: 8443}]
---
apiVersion: v1
kind: Pod
metadata: {name: payments}
spec:
  containers:
  - name: c
    image: nicolaka/netshoot
    command: ["sleep", "3600"]
    volumeMounts: [{name: certs, mountPath: /certs}]
  volumes: [{name: certs, secret: {secretName: card-provider, items: [{key: tls.crt, path: ca.crt}]}}]
EOF
kubectl wait --for=condition=Ready pod/card-provider pod/payments --timeout=180s
```

### Capture one call

Start `tcpdump` in the background inside `payments`, make one charge, then stop the capture. `$!` is the process ID of the last background command, so `kill $!` stops exactly that `tcpdump` and nothing else. `SSLKEYLOGFILE` asks curl to write out its session keys. Ignore it until the last section.

```bash
# [mac]
kubectl exec payments -- sh -c '
  tcpdump -i eth0 -w /tmp/tls13.pcap port 443 2>/dev/null & sleep 1
  SSLKEYLOGFILE=/tmp/keys curl -s --cacert /certs/ca.crt https://card-provider/charge?amount=42
  sleep 1; kill $!'
```

```
approved
```

Now list every packet that opens the connection or carries data, with its time in seconds since the first packet, its sender, and its payload size in bytes:

```bash
# [mac]
kubectl exec payments -- tshark -r /tmp/tls13.pcap -Y 'tcp.flags.syn==1 or tcp.len>0' \
  -T fields -e frame.time_relative -e ip.src -e tcp.len -e _ws.col.Info
```

```
0.000000000	10.244.1.34	0	37732 → 443 [SYN] Seq=0 Win=65495 Len=0 MSS=65495 SACK_PERM TSval=1679413004 TSecr=0 WS=1024
0.000120000	10.96.244.228	0	443 → 37732 [SYN, ACK] Seq=0 Ack=1 Win=65483 Len=0 MSS=65495 SACK_PERM TSval=99950278 TSecr=1679413004 WS=1024
0.014167000	10.244.1.34	1564	Client Hello (SNI=card-provider)
0.022289000	10.96.244.228	2426	Server Hello, Change Cipher Spec, Application Data, Application Data, Application Data, Application Data
0.023784000	10.244.1.34	80	Change Cipher Spec, Application Data
0.023874000	10.96.244.228	255	Application Data
0.023891000	10.244.1.34	115	Application Data
0.023907000	10.96.244.228	255	Application Data
3.026308000	10.96.244.228	134	Application Data
3.026435000	10.96.244.228	31	Application Data
3.026945000	10.244.1.34	24	Application Data
```

Read it as a timeline. `10.244.1.34` is `payments`. The other address is the `card-provider` Service's cluster IP. The capture ran inside the Pod, before kube-proxy rewrote that address to a Pod's address (Act V 04).

| Time (s) | What happened | What it tells you |
|---|---|---|
| 0.000 | `SYN`, `SYN, ACK` | the network answered in a tenth of a millisecond |
| 0.014–0.024 | from `Client Hello` to the end of the handshake | the whole TLS handshake took 10 ms |
| 0.024 | 115 bytes from `payments` | the request went out |
| **3.026** | 134 + 31 bytes from the provider | **the answer came back three seconds later** |

That answers (b). Without one decrypted byte, the wire says the connection was fast, the handshake was fast, and the provider sat on the request for three seconds before answering. The reply to "Are you sure it's us?" is a capture with timestamps.

(The two 255-byte records from the provider at 0.024 are TLS 1.3 session tickets, which let the next connection skip part of the handshake. TLS 1.3 encrypts those too, so on the wire they look like data.)

### What the hello gives away

The first message of every TLS connection, `ClientHello`, is sent before any key exists, so it can't be encrypted (Act VIII 06). Ask `tshark` for the two fields Act III 05 met in it:

```bash
# [mac]
kubectl exec payments -- tshark -r /tmp/tls13.pcap -Y 'tls.handshake.type==1' -T fields \
  -e tls.handshake.extensions_server_name -e tls.handshake.extensions_alpn_str
```

```
card-provider	h2,http/1.1
```

The host name (SNI, server name indication) and the protocols the client offered (ALPN, application-layer protocol negotiation): `h2`, which is HTTP/2, or `http/1.1`. Anyone on the path can read both, so the host name is visible but the path is not. A newer extension, Encrypted Client Hello (ECH), hides the host name too, and only works where both ends support it.

Now the certificate. Capture a second call, this time limited to TLS 1.2 with `--tls-max 1.2`, and ask both captures for the certificate's name (handshake type 11 is `Certificate`):

```bash
# [mac]
kubectl exec payments -- sh -c '
  tcpdump -i eth0 -w /tmp/tls12.pcap port 443 2>/dev/null & sleep 1
  curl -s --tls-max 1.2 --cacert /certs/ca.crt https://card-provider/ >/dev/null
  sleep 1; kill $!'
for f in tls12 tls13; do
  echo "$f: $(kubectl exec payments -- tshark -r /tmp/$f.pcap -Y 'tls.handshake.type==11' -T fields -e x509ce.dNSName)"
done
```

```
tls12: card-provider
tls13: 
```

Under TLS 1.2 the server's certificate crosses the wire in plain text. Under TLS 1.3 it is encrypted, because TLS 1.3 switches to encryption straight after `ServerHello`. That's the rest of (a): host name yes, certificate only on TLS 1.2, path and response code no.

This matters for identity. In a mesh, the *client* also sends a certificate (mutual TLS, Act X 09), and that certificate is the caller's workload identity. On TLS 1.3, someone watching the wire can't read it. Only the end that decrypts can, which is lesson 06e.

All of this is **connection metadata**: who talked to whom, which name was asked for, when, and how many bytes went each way. You get it without a key, from any place on the path. A flow log records exactly these fields for every connection. Cilium's Hubble is one. Act X 09 showed how to switch it on but did not run it.

### The key log: when the client cooperates

Back to the `SSLKEYLOGFILE` from the first capture. Look at what curl wrote, printing only the first word of each line, because the rest are secrets:

```bash
# [mac]
kubectl exec payments -- cut -d' ' -f1 /tmp/keys
```

```
SERVER_HANDSHAKE_TRAFFIC_SECRET
EXPORTER_SECRET
SERVER_TRAFFIC_SECRET_0
CLIENT_HANDSHAKE_TRAFFIC_SECRET
CLIENT_TRAFFIC_SECRET_0
```

Those are the TLS 1.3 traffic secrets for both directions. Act VIII 04 is why they're enough: both ends derive the same session keys from the key exchange, and those keys are the only thing the encryption depends on. Whoever holds them can read the session. Give the same capture and that file to `tshark`:

```bash
# [mac]
kubectl exec payments -- tshark -r /tmp/tls13.pcap -o tls.keylog_file:/tmp/keys -Y 'tcp.len>0' \
  -T fields -e frame.time_relative -e _ws.col.Protocol -e _ws.col.Info
```

```
0.014167000	TLSv1.2	Client Hello (SNI=card-provider)
0.022289000	TLSv1.3	Server Hello, Change Cipher Spec, Encrypted Extensions, Certificate, Certificate Verify, Finished
0.023784000	TLSv1.3	Change Cipher Spec, Finished
0.023874000	TLSv1.3	New Session Ticket
0.023891000	HTTP	GET /charge?amount=42 HTTP/1.1 
0.023907000	TLSv1.3	New Session Ticket
3.026308000	TLSv1.3	[TLS segment of a reassembled PDU]
3.026435000	HTTP	HTTP/1.1 200 OK 
3.026945000	TLSv1.3	Alert (Level: Warning, Description: Close Notify)
```

The same packets, now readable: the certificate inside the handshake, `GET /charge?amount=42`, and `200 OK` three seconds later. That answers (c). You need the session keys, and only the two ends have them. The client wrote them out because you asked it to.

(The first line says `TLSv1.2` because a TLS 1.3 `ClientHello` labels itself 1.2 for compatibility with old middleboxes. The real version is agreed inside it.)

**A key log is a plain-text copy of everything in those sessions.** Treat it as a secret. Under the General Data Protection Regulation (GDPR), its contents are the personal data the encryption was protecting. Use it on a test client, never switch it on in production, and delete it when you are done. It is a debugging tool, not a monitoring tool.

### The middle, and why it fails here

Company firewalls that "inspect TLS" stand in the middle. They end the client's TLS connection themselves, presenting a certificate of their own, and open a second connection to the real server. That works only if the client trusts the certificate authority (CA) that signed the firewall's certificate, so companies install that CA on every laptop (Act VIII 05: a certificate is a claim someone vouched for). `payments` trusts exactly one certificate, `/certs/ca.crt`. Play the firewall: inside `payments`, start a stand-in server with a new certificate for the same name, `card-provider`, and point `curl` at it with `--resolve`, which overrides the address for that one name:

```bash
# [mac]
kubectl exec payments -- sh -c '
  openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj "/CN=card-provider" \
    -addext "subjectAltName=DNS:card-provider" -keyout /tmp/mitm.key -out /tmp/mitm.crt 2>/dev/null
  openssl s_server -quiet -accept 4433 -cert /tmp/mitm.crt -key /tmp/mitm.key -www >/dev/null 2>&1 & sleep 1
  curl -sS --cacert /certs/ca.crt --resolve card-provider:4433:127.0.0.1 https://card-provider:4433/
  echo "curl exit: $?"
  kill $!'
```

```
curl: (60) SSL certificate OpenSSL verify result: self-signed certificate (18)
More details here: https://curl.se/docs/sslcerts.html

curl failed to verify the legitimacy of the server and therefore could not
establish a secure connection to it. To learn more about this situation and
how to fix it, please visit the webpage mentioned above.
curl exit: 60
```

The right name, the wrong voucher, so `curl` refuses before sending a byte. Inside a mesh, the middle fails for a second reason: the server also demands a client certificate, which a firewall can't produce.

### What the wire cannot tell you

- **What was asked for, and what came back.** The path, headers, body and status code are all encrypted.
- **Who the caller is.** On TLS 1.3 the client certificate is encrypted too. A source IP is not an identity (lesson 06c).
- **Why the provider was slow.** The wire shows *that* the three seconds were the provider's. Only the provider's own traces can show why.

### Tear it down

```bash
# [mac]
kubectl delete pod card-provider payments
kubectl delete service card-provider
kubectl delete configmap provider
kubectl delete secret card-provider
cd .. && rm -rf wire
kubectl get all
```

Only `service/kubernetes` should be left.

> **Check yourself**
>
> 1. Name four things a capture of a TLS 1.3 connection shows without any key.
> 2. How did the timeline show that the provider, not the network, spent the three seconds?
> 3. Why can you read the server's certificate on TLS 1.2 but not on TLS 1.3?
> 4. Why is a key log enough to decrypt a session, and why must it never be on in production?
> 5. A firewall wants to inspect `payments`' calls. Why would `payments` refuse it?

> **You understand this when you can** capture one HTTPS call and say, from timing alone, whether the time went to the network, the handshake or the server; name what `ClientHello` gives away; decrypt a session with the client's key log and say why that works; and explain why inspection in the middle needs the client's trust.

**New words:** connection metadata · key log

**Not in this lesson:** running a flow log (Hubble), and Encrypted Client Hello in practice.

**Where you are now:** you can tell what an encrypted connection reveals without a key, and you know that reading inside it needs the keys from one of its two ends.

**Which raises:** inside a mesh, *every* call between Pods is encrypted, and you own both ends. **Somewhere inside each Pod the traffic must still be plain text. Where, and who may look there?**

---

↑ **[Act XI overview](README.md)** · Prev: **[Whose request was it](06c-whose-request-was-it.md)** · Next: **[Where the plain text lives in a mesh](06e-where-the-plain-text-lives.md)** →
