# Where the plain text lives in a mesh

Lesson 06d stood on the wire and found that an encrypted call still gives away its host name, its timing and its sizes, and nothing else. To read inside, you needed the keys from one of the two ends.

In a mesh, you own both ends. Here is the situation. A team turns on strict mutual TLS (mTLS) between all their Pods, as Act X 09b did. A week later a call from `checkout` to `payments` starts failing in a way only the request headers would explain. The node `tcpdump` that found last month's bug now shows nothing but ciphertext. "We turned on mTLS and lost our eyes," says the team. They haven't lost them. The plain text has moved to a place they haven't looked.

> **Predict first —** commit to an answer for each.
> **(a)** With a sidecar, where inside the `payments` Pod is the call still plain text? Name the interface.
> **(b)** The proxy beside `payments` checked the caller's certificate. How could the `payments` app itself learn who called it, without doing any TLS?
> **(c)** Who is allowed to look at that plain text?

### The map: one call, two hops inside the Pod

Act X 09b showed the redirect. Inbound traffic to the Pod is sent to the proxy (port 15006), and the proxy makes a new connection to the app, from the address `127.0.0.6`. Put the encryption on that picture:

```
  checkout Pod                       payments Pod
 ┌───────────────────────┐          ┌───────────────────────────────────────┐
 │ curl ──► proxy        │ ═mTLS══► │ eth0 ──► proxy ──────► payments app   │
 │ plain    encrypts     │  cipher  │ cipher   decrypts      plain, on lo,  │
 │                       │   text   │                        from 127.0.0.6 │
 └───────────────────────┘          └───────────────────────────────────────┘
```

| Interface in the `payments` Pod | What crosses it | What you can read |
|---|---|---|
| `eth0` | the mTLS connection from `checkout`'s proxy | lesson 06d's metadata only |
| `lo` (loopback) | the proxy's plain HTTP to the app | everything, including headers the proxy added |
| the proxy's own log | one line per request it handled | whatever its log format says, including the caller's identity |

### The bench

You need a kind cluster with no leftover `shop` namespace, plus `helm` (Act VII 08). This repeats Act X 09b's install, with one change: `mesh-values.yaml` turns on the proxies' access log, and picks its fields. The tarball URL is for an Apple-silicon Mac; pick yours from the [release page](https://github.com/istio/istio/releases/tag/1.31.2).

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act11.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
mkdir -p plaintext && cd plaintext
curl -sL https://github.com/istio/istio/releases/download/1.31.2/istio-1.31.2-osx-arm64.tar.gz | tar xz
cat >| mesh-values.yaml <<'EOF'
pilot: {resources: {requests: {memory: 256Mi}}}
meshConfig:
  accessLogFile: /dev/stdout          # every proxy writes one line per request it handles
  accessLogFormat: "%REQ(:METHOD)% %REQ(:PATH)% %RESPONSE_CODE% %DURATION%ms peer=%DOWNSTREAM_PEER_URI_SAN%\n"
EOF
kubectl create namespace istio-system
helm install istio-base istio-1.31.2/manifests/charts/base -n istio-system --wait >/dev/null
helm install istiod istio-1.31.2/manifests/charts/istio-control/istio-discovery -n istio-system \
  -f mesh-values.yaml --wait >/dev/null
kubectl -n istio-system get pods
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse, so the commands work a second time.) Lines that only say an object was `created` are left out of the outputs below.

```
NAME                      READY   STATUS    RESTARTS   AGE
istiod-7646bddb8c-77qvt   1/1     Running   0          4s
```

(The `pilot` line lowers the memory `istiod` asks for, so it fits beside everything else on a laptop cluster, as in Act X 09b.) `%DOWNSTREAM_PEER_URI_SAN%` is the field to notice in the log format. It is the identity inside the certificate of whoever connected to this proxy (the "downstream" side): the SPIFFE ID from Act X 09.

Now two Pods with their own ServiceAccounts, so that each has its own identity, and a policy that refuses anything except mTLS. `payments.py` answers every call and repeats one request header back, so you can see what the proxy hands the app:

```bash
# [mac]
cat >| payments.py <<'EOF'
import http.server

class Payments(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        caller = self.headers.get("x-forwarded-client-cert", "none")   # added by the sidecar
        body = f"charged\nxfcc: {caller}\n".encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a): pass

http.server.HTTPServer(("0.0.0.0", 8080), Payments).serve_forever()
EOF
kubectl create namespace shop
kubectl label namespace shop istio-injection=enabled
kubectl -n shop create serviceaccount checkout
kubectl -n shop create serviceaccount payments
kubectl -n shop create configmap payments --from-file=payments.py
kubectl -n shop apply -f - <<'EOF'
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata: {name: default}
spec: {mtls: {mode: STRICT}}        # refuse anything that is not mutual TLS
---
apiVersion: v1
kind: Pod
metadata: {name: payments, labels: {app: payments}}
spec:
  serviceAccountName: payments
  containers:
  - name: payments
    image: python:3.12-slim
    command: ["python3", "/app/payments.py"]
    volumeMounts: [{name: app, mountPath: /app}]
  volumes: [{name: app, configMap: {name: payments}}]
---
apiVersion: v1
kind: Service
metadata: {name: payments}
spec:
  selector: {app: payments}
  ports: [{name: http, port: 8080}]
---
apiVersion: v1
kind: Pod
metadata: {name: checkout}
spec:
  serviceAccountName: checkout
  containers:
  - {name: checkout, image: nicolaka/netshoot, command: ["sleep", "3600"]}
EOF
kubectl -n shop wait --for=condition=Ready pod/payments pod/checkout --timeout=180s
kubectl -n shop get pods
```

```
namespace/shop created
namespace/shop labeled
serviceaccount/checkout created
serviceaccount/payments created
configmap/payments created
peerauthentication.security.istio.io/default created
pod/payments created
service/payments created
pod/checkout created
pod/payments condition met
pod/checkout condition met
NAME       READY   STATUS    RESTARTS   AGE
checkout   2/2     Running   0          3s
payments   2/2     Running   0          3s
```

`2/2` on each Pod: the app and its proxy.

### Look on both interfaces

Join the `payments` Pod with a debug container (Act V 08b). It needs to capture packets, so use the `netadmin` profile (Act V 08d), which adds the `NET_ADMIN` and `NET_RAW` capabilities. The `until` loop waits until the debug container is running, because `kubectl debug` returns before it starts. Then start one capture on `eth0` and one on `lo`, writing each one's process ID to a file so you can stop exactly those two later:

```bash
# [mac]
kubectl -n shop debug payments --image=nicolaka/netshoot --profile=netadmin --target=payments --container=dbg -- sleep 3600
until [ "$(kubectl -n shop get pod payments -o jsonpath='{.status.ephemeralContainerStatuses[0].state.running}')" ]; do sleep 1; done
kubectl -n shop exec payments -c dbg -- sh -c '
  tcpdump -i eth0 -w /tmp/eth0.pcap port 8080 >/dev/null 2>&1 & echo $! > /tmp/eth0.pid
  tcpdump -i lo   -w /tmp/lo.pcap   port 8080 >/dev/null 2>&1 & echo $! > /tmp/lo.pid'
```

```
Targeting container "payments". If you don't see processes from this container it may be because the container runtime doesn't support this feature.
```

Now make the call from `checkout`, then stop both captures by their process IDs:

```bash
# [mac]
kubectl -n shop exec checkout -c checkout -- curl -s payments:8080/charge
kubectl -n shop exec payments -c dbg -- sh -c 'kill $(cat /tmp/eth0.pid) $(cat /tmp/lo.pid)'
```

```
charged
xfcc: By=spiffe://cluster.local/ns/shop/sa/payments;Hash=6b0dc41db61f3ef60a35e0bfea5f70f28f51788e36289907e7ea583a9ba3f2f9;Subject="";URI=spiffe://cluster.local/ns/shop/sa/checkout
```

The app answered, and the header it repeated is the answer to (b). Hold that for a moment and read the wire first.

### On `eth0`: lesson 06d again

Port 8080 isn't a usual TLS port, so tell `tshark` to read it as TLS with `-d tcp.port==8080,tls` ("decode as"):

```bash
# [mac]
kubectl -n shop exec payments -c dbg -- tshark -r /tmp/eth0.pcap -d tcp.port==8080,tls -Y 'tcp.flags.syn==1 or tcp.len>0' \
  -T fields -e ip.src -e tcp.len -e _ws.col.Info
kubectl -n shop exec payments -c dbg -- tshark -r /tmp/eth0.pcap -d tcp.port==8080,tls -Y 'tls.handshake.type==1' \
  -T fields -e tls.handshake.extensions_server_name -e tls.handshake.extensions_alpn_str
echo "certificates readable on the wire: $(kubectl -n shop exec payments -c dbg -- tshark -r /tmp/eth0.pcap -d tcp.port==8080,tls -Y 'tls.handshake.type==11' | wc -l | tr -d ' ')"
```

```
10.244.0.44	0	55158 → 8080 [SYN] Seq=0 Win=65495 Len=0 MSS=65495 SACK_PERM TSval=623549832 TSecr=0 WS=1024
10.244.0.43	0	8080 → 55158 [SYN, ACK] Seq=0 Ack=1 Win=65483 Len=0 MSS=65495 SACK_PERM TSval=30708100 TSecr=623549832 WS=1024
10.244.0.44	304	Client Hello (SNI=outbound_.8080_._.payments.shop.svc.cluster.local)
10.244.0.43	2162	Server Hello, Change Cipher Spec, Application Data
10.244.0.44	1949	Change Cipher Spec, Application Data
10.244.0.44	754	Application Data
10.244.0.43	4561	Application Data, Application Data
outbound_.8080_._.payments.shop.svc.cluster.local	istio-http/1.1,istio,http/1.1
certificates readable on the wire: 0
```

Lesson 06d's picture, with two things worth reading:

- **The metadata says more than you might expect.** Istio's proxies put the destination Service, namespace and port into the SNI. The protocols offered (`istio-http/1.1`) say this is mesh traffic carrying HTTP. Someone on the wire learns who is calling which Service, without a key.
- **The caller's identity is encrypted.** The 1,949 bytes `checkout` sends after `Server Hello` include its certificate, and on TLS 1.3 that is encrypted. Zero certificates are readable. The SPIFFE ID isn't on the wire for anyone to read.

### On `lo`: the plain text

Now the other capture. List the HTTP requests that crossed loopback, and then every header of that request, one per line:

```bash
# [mac]
kubectl -n shop exec payments -c dbg -- tshark -r /tmp/lo.pcap -Y http.request -T fields \
  -e ip.src -e http.request.method -e http.request.uri
kubectl -n shop exec payments -c dbg -- tshark -r /tmp/lo.pcap -Y http.request -T fields -e http.request.line \
  | tr ',' '\n' | sed 's/\\r\\n//'
```

```
127.0.0.6	GET	/charge
host: payments:8080
user-agent: curl/8.23.0
accept: */*
x-forwarded-proto: http
x-request-id: 8eb69e8e-1599-4eef-95dd-7af0cd927641
x-envoy-attempt-count: 1
x-forwarded-client-cert: By=spiffe://cluster.local/ns/shop/sa/payments;Hash=6b0dc41db61f3ef60a35e0bfea5f70f28f51788e36289907e7ea583a9ba3f2f9;Subject="";URI=spiffe://cluster.local/ns/shop/sa/checkout
```

That answers (a). The whole request is plain text on `lo`, sent from `127.0.0.6`. That's the address Act X 09b's `iptables` rules set aside for the proxy's own traffic to the app. Same `tcpdump`, one interface over, and nothing to decrypt.

It also answers (b). The proxy added **`x-forwarded-client-cert`** (XFCC). It is the proxy's report of the certificate it checked:

- `URI=` is the caller, `spiffe://cluster.local/ns/shop/sa/checkout`.
- `By=` is the identity it was presented to, the `payments` ServiceAccount.
- `Hash=` is a fingerprint of the caller's certificate.

The app learns who called without touching TLS, because the proxy tells it. But lesson 06c showed a header anyone could forge. Is this one different? Try forging it twice: once from `checkout`, which is in the mesh, and once from a Pod outside the mesh:

```bash
# [mac]
kubectl -n shop exec checkout -c checkout -- curl -s payments:8080/charge -H 'x-forwarded-client-cert: URI=spiffe://cluster.local/ns/shop/sa/admin'
kubectl create namespace outside
kubectl -n outside run plain --image=nicolaka/netshoot -- sleep 3600
kubectl -n outside wait --for=condition=Ready pod/plain --timeout=120s
kubectl -n outside exec plain -- curl -s -m 5 payments.shop:8080/charge -H 'x-forwarded-client-cert: URI=spiffe://cluster.local/ns/shop/sa/admin'
kubectl delete namespace outside
```

```
charged
xfcc: By=spiffe://cluster.local/ns/shop/sa/payments;Hash=ccec796d82de4845053662ef13dd7a795676dc0b0f36b8ef8a4dddd94f3e5a5c;Subject="";URI=spiffe://cluster.local/ns/shop/sa/checkout
namespace/outside created
pod/plain created
pod/plain condition met
command terminated with exit code 56
namespace "outside" deleted
```

(This output is from a second run, so the `Hash=` differs from the one above.) From inside the mesh, the forged `admin` never reached the app: the proxy replaced the header with what the certificate actually said, `checkout`. From outside, the connection was cut before any request was read (curl exit 56: the connection was reset), because `PeerAuthentication: STRICT` refuses anything that isn't mutual TLS. **So the app may trust XFCC for one reason: the only way in is through its own proxy, and the proxy writes the header itself.** Turn off `STRICT`, or let a port bypass the proxy, and that reason is gone.

### The proxy's own record

The proxy decrypted the call, so it can describe it. That's what `mesh-values.yaml` asked for:

```bash
# [mac]
kubectl -n shop logs payments -c istio-proxy | tail -1
```

```
GET /charge 200 1ms peer=spiffe://cluster.local/ns/shop/sa/checkout
```

Method, path, response code, duration, and the caller's verified identity, written by the receiving proxy, for every call, with no change to the app. **This is the production answer: observe at the end that decrypts, not on the wire.** The same proxy counts these calls as `istio_requests_total` (Act X 09b), and can send its own span to a Collector (lesson 06b). Lesson 06's ceiling still holds, though: the proxy sees the request enter and leave, never what the app did in between.

### Who may look

You read every header of a payment call above. What made that possible was a debug container with `NET_ADMIN`, so the plain text on `lo` is exactly as private as the right to run `kubectl debug` on that Pod. That answers (c). Act X 03b's guards (who may create `pods/ephemeralcontainers`, and which profiles Pod Security admits) are therefore observability controls too. And a privileged shell on the node (Act V 08d) reaches every Pod's `lo` on that node. Encryption between Pods protects the network, not the node.

### What this cannot see

- **What the app did between receiving and answering.** The proxy only sees the edges (lesson 06).
- **Traffic that skips the proxy.** A Pod started without injection, or a port the mesh doesn't capture, leaves no log line, which is why the `STRICT` policy matters.
- **Who the person is.** XFCC names the calling *workload*. The person behind the request is lesson 06c's token and `baggage`, which this proxy carried through untouched.

### Tear it down

```bash
# [mac]
kubectl delete namespace shop
helm uninstall istiod istio-base -n istio-system >/dev/null
kubectl delete namespace istio-system
kubectl get crd -o name | grep istio.io | xargs kubectl delete >/dev/null   # helm leaves a chart's CRDs behind
kubectl get crd | grep -c istio
cd .. && rm -rf plaintext
```

`grep -c istio` counts the Istio CRDs left behind. It should print `0`.

> **Check yourself**
>
> 1. Why is the call plain text on `lo` but not on `eth0`?
> 2. Which two facts did the wire give away about a mesh call, and which fact did it hide?
> 3. What is `x-forwarded-client-cert`, who writes it, and when may the app trust it?
> 4. Why is the receiving proxy's access log a better place to observe than a capture?
> 5. Why are the rules about `kubectl debug` also rules about who may read traffic?

> **You understand this when you can** find the plain text of a mesh call inside the Pod and say why it's there; read the caller's workload identity from the header the proxy adds and from its access log; and say who can see that plain text, and which controls decide it.

**New words:** forwarded client certificate · access log

**Not in this lesson:** the proxies' own spans; ambient mode, where no sidecar sits in the Pod and the plain text exists in a node-level proxy instead.

**Where you are now:** you know where the plain text of an encrypted call exists, which program can describe it, and that the right to look is an access control like any other.

**Which raises:** a vendor's agent in your cluster talks TLS to somewhere. It has no sidecar, it won't write a key log, and the vendor won't help. **Is there anywhere left to stand?** ([Act XII 02b](../act-12-ebpf/02b-reading-it-before-it-is-encrypted.md) answers that, from inside the process.)

---

↑ **[Act XI overview](README.md)** · Prev: **[What the wire still tells you](06d-what-the-wire-still-tells-you.md)** · Next: **[Breaking it on purpose](07-breaking-it-on-purpose.md)** →
