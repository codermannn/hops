# Whose request was it

Lesson 06b followed a slow p99 to one trace and one log line. Every span in it said which *service* did the work. None of them said who asked.

Here is the ticket that makes that matter. Support writes: "Customer 4471 says they were charged twice at 14:02. Was it us?" The payments log has thousands of `charged card` lines that afternoon, and none of them names a customer. The traces exist, but you can only find a trace by its ID, a service or a duration. "Everything customer 4471 caused" is a question nothing in 06b can answer.

> **Predict first —** commit to an answer for each.
> **(a)** Which program in the chain actually *knows* who the caller is, and how does it know?
> **(b)** You copy the customer's ID into a header so every service can log it. What stops someone from sending that header with somebody else's ID?
> **(c)** You decide not to store the customer number itself, only its SHA-256 hash. Customer numbers have up to six digits. How long would it take someone to turn your hashes back into customer numbers?

### The map: four things that look like "who"

| What | Example | Who proves it | Where it is recorded |
|---|---|---|---|
| The person | `sub` (subject) in the token: `4471` | the issuer's signature (Act IX 04) | the gateway, once, as a pseudonym (defined below) |
| The program they came through | `azp` (authorized party): `shop-web` | the same signature | beside the person |
| The calling workload | a mesh certificate's SPIFFE ID (Act X 09) | mutual TLS between proxies | lesson 06e |
| The source IP address | `10.244.1.7` | nobody | not an identity: NAT rewrites it (Act IV 03d) |

The first two rows together are the **end-user identity**: who a request is on behalf of, a person or a program. **Only a program that verifies a credential knows who the caller is.** That answers (a). Everything after it is passing on what it was told. So the plan is: verify the token once at the front door, write the identity down as a label, and carry the label along with `traceparent`.

The label travels in a second header from the same standard as `traceparent`, written by the World Wide Web Consortium (W3C): **`baggage`**. It is a list of `key=value` pairs that every service copies onward, the same way they copy `traceparent`.

```
 client ──Bearer token──► gateway ──► checkout ──► payments
                          verifies    copies       copies, and checks
                          the token   baggage      the token itself
                          │
                          └─ writes  baggage: enduser.id=<pseudonym>,client.id=shop-web
```

### The bench

The same `netlab` cluster. You also need `openssl` and `python3` on your Mac, which Act IX already used.

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act11.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
mkdir -p whose && cd whose
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse, so the commands work a second time.)

### An issuer, by hand

Act IX's tokens came from Keycloak. Here you play the issuer yourself, so that you can see every field. Make an RSA key pair, and a script that signs a token with it:

```bash
# [mac]
openssl genrsa -out issuer.pem 2048
cat >| mint.py <<'PY'
import base64, json, subprocess, sys, time

def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

sub, azp = sys.argv[1], sys.argv[2]         # who, and through which program (Act IX 05)
head = b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
body = b64(json.dumps({"sub": sub, "azp": azp, "aud": "shop", "exp": int(time.time()) + 3600}).encode())
sig = subprocess.run(["openssl", "dgst", "-sha256", "-sign", "issuer.pem"],
                     input=f"{head}.{body}".encode(), capture_output=True, check=True).stdout
print(f"{head}.{body}.{b64(sig)}")
PY
ANA=$(python3 mint.py 4471 shop-web)
JOB=$(python3 mint.py service-account-report-job report-job)
echo $ANA | cut -d. -f2 | python3 -c "import base64,sys; s=sys.stdin.read().strip(); print(base64.urlsafe_b64decode(s+'='*(-len(s)%4)).decode())"
```

```
{"sub": "4471", "azp": "shop-web", "aud": "shop", "exp": 1795825868}
```

Two tokens. `ANA` is customer 4471, signed in through the web shop. `JOB` is a nightly report job using its own client credentials (Act IX 05). For a machine, `sub` is the account the issuer made for that client. So a person and a program arrive in the same two fields.

### One script, three roles

`shop.py` is one service script that runs as three Pods. Their environment sets the role:

- As **`gateway`**, it verifies the token, turns `sub` into a pseudonym, and *writes* the `baggage`.
- As **`checkout`**, it only copies what it received.
- As **`payments`**, it copies, and also checks the token itself (`CHECK_TOKEN=true`).

Every Pod writes the baggage into its log lines and its span attributes.

```bash
# [mac]
cat >| shop.py <<'PY'
import http.server, urllib.request, urllib.error, os, secrets, time, json, hmac, hashlib, base64

NAME = os.environ["NAME"]
DOWNSTREAM = os.environ.get("DOWNSTREAM", "")
SPANS = "http://tempo:4318/v1/traces"
GATEWAY = NAME == "gateway"                     # the only Pod that turns a token into an identity
CHECK_TOKEN = os.environ.get("CHECK_TOKEN") == "true"   # verify the token here too
ISSUER_N = int(os.environ["ISSUER_N"], 16)      # the issuer's public modulus (e is 65537)
KEY = os.environ.get("PSEUDONYM_KEY", "").encode()

def b64(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))

def verify(token):            # Act IX 04's four checks, with the signature check written as arithmetic
    if token.count(".") != 2: raise ValueError("no token")
    head, body, sig = token.split(".")
    if json.loads(b64(head))["alg"] != "RS256": raise ValueError("algorithm not allowed")
    digest = hashlib.sha256(f"{head}.{body}".encode()).digest()
    want = bytes.fromhex("3031300d060960864801650304020105000420") + digest   # "SHA-256:" + digest
    want = b"\x00\x01" + b"\xff" * (256 - 3 - len(want)) + b"\x00" + want      # PKCS #1 v1.5 padding
    if pow(int.from_bytes(b64(sig), "big"), 65537, ISSUER_N).to_bytes(256, "big") != want:
        raise ValueError("bad signature")
    claims = json.loads(b64(body))
    if claims["aud"] != "shop": raise ValueError("wrong audience")
    if claims["exp"] < time.time(): raise ValueError("expired")
    return claims

def pseudonym(sub):           # HMAC (Act VIII 02): only a holder of KEY can compute it
    return hmac.new(KEY, sub.encode(), hashlib.sha256).hexdigest()[:16]

def send_span(trace_id, span_id, parent, start, attrs):
    span = {"traceId": trace_id, "spanId": span_id, "parentSpanId": parent, "name": f"GET {NAME}",
            "kind": 2, "startTimeUnixNano": str(start), "endTimeUnixNano": str(time.time_ns()),
            "attributes": [{"key": k, "value": {"stringValue": v}} for k, v in attrs.items()]}
    body = {"resourceSpans": [{"resource": {"attributes": [
        {"key": "service.name", "value": {"stringValue": NAME}}]}, "scopeSpans": [{"spans": [span]}]}]}
    urllib.request.urlopen(urllib.request.Request(SPANS, json.dumps(body).encode(),
                           {"Content-Type": "application/json"}), timeout=2)

class Handler(http.server.BaseHTTPRequestHandler):
    def answer(self, code, text, trace_id, attrs):
        print(json.dumps({"trace_id": trace_id, **attrs, "msg": text}), flush=True)
        self.send_response(code); self.end_headers(); self.wfile.write(f"{text}\n".encode())

    def do_GET(self):
        start, span_id = time.time_ns(), secrets.token_hex(8)
        auth = self.headers.get("Authorization", "")
        incoming = self.headers.get("traceparent")
        trace_id, parent = incoming.split("-")[1:3] if incoming else (secrets.token_hex(16), "")
        baggage = self.headers.get("baggage", "")
        try:
            if GATEWAY or CHECK_TOKEN:
                claims = verify(auth.removeprefix("Bearer "))
            if GATEWAY:       # write the identity down once, as a label for everyone after
                baggage = f"enduser.id={pseudonym(claims['sub'])},client.id={claims['azp']}"
        except Exception as e:
            return self.answer(401, f"refused: {e}", trace_id, {})
        attrs = dict(kv.split("=", 1) for kv in baggage.split(",") if kv)
        code, text = 200, os.environ.get("MSG", "served")
        if DOWNSTREAM:
            try:
                urllib.request.urlopen(urllib.request.Request(f"http://{DOWNSTREAM}:8080/", headers={
                    "traceparent": f"00-{trace_id}-{span_id}-01", "baggage": baggage,
                    "Authorization": auth}), timeout=5)
            except urllib.error.HTTPError as e:
                code, text = 502, f"{DOWNSTREAM} said {e.code}"
        self.answer(code, text, trace_id, attrs)
        send_span(trace_id, span_id, parent, start, attrs)
    def log_message(self, *a): pass

http.server.ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
PY
```

Read `verify` against Act IX 04's four checks. The verifier picks the algorithm, then checks the signature, the audience and the expiry. Act IX checked the signature with the `cryptography` library. The slim Python image here doesn't have it, so the check is written out. An RSA public key is two numbers: the **modulus** `n` (2048 bits here, so 256 bytes) and the exponent `e`, which is 65537 for almost every key (Act IX 04 met both). Raise the signature to the power `e`, modulo `n`. The result must be exactly this 256-byte block, which the Public-Key Cryptography Standards (PKCS) #1 define:

| Bytes | What they are |
|---|---|
| `00 01` | "this is a signature block" |
| `ff ff …` | padding, to fill 256 bytes |
| `00` | the end of the padding |
| `3031300d…0420` (19 bytes) | "what follows is a SHA-256 digest" |
| 32 bytes | the SHA-256 digest of the token's first two parts |

`256 - 3 - len(want)` is how many `ff` bytes fit. That comparison is the whole of RSA verification.

A **pseudonym** is a stand-in for a person: the same person always gets the same one, so you can search by it, but it doesn't say who they are. `pseudonym` is the function that makes one, and the line that answers (c); you will test it in a moment. It is an **HMAC** (Act VIII 02) of the customer number, so only a program that holds `KEY` can compute it.

Now start Tempo (taking spans directly this time, with no Collector in between), then the three Pods and a client. The `run` function writes one Pod and its Service. Its arguments are the name, the next service to call, and any extra environment lines. Those lines are pasted into the YAML as they are, so each must start with four spaces. The client is `nicolaka/netshoot` because it has `curl`, which makes sending headers short:

```bash
# [mac]
cat >| tempo.yaml <<'EOF'
apiVersion: v1
kind: ConfigMap
metadata: {name: tempo}
data:
  tempo.yaml: |
    server: {http_listen_port: 3200}
    distributor:
      receivers:
        otlp:
          protocols:
            http: {endpoint: "0.0.0.0:4318"}   # spans straight from the services this time
    storage:
      trace:
        backend: local
        local: {path: /var/tempo/traces}
        wal: {path: /var/tempo/wal}
---
apiVersion: v1
kind: Pod
metadata: {name: tempo, labels: {app: tempo}}
spec:
  containers:
  - name: c
    image: grafana/tempo:2.6.1
    args: ["-config.file=/etc/tempo/tempo.yaml"]
    volumeMounts: [{name: conf, mountPath: /etc/tempo}, {name: data, mountPath: /var/tempo}]
  volumes: [{name: conf, configMap: {name: tempo}}, {name: data, emptyDir: {}}]
---
apiVersion: v1
kind: Service
metadata: {name: tempo}
spec:
  selector: {app: tempo}
  ports: [{name: otlp, port: 4318}, {name: query, port: 3200}]
EOF
kubectl apply -f tempo.yaml
kubectl create configmap shop --from-file=shop.py \
  --from-literal=issuer-n=$(openssl rsa -in issuer.pem -noout -modulus | cut -d= -f2)
kubectl create secret generic pseudonym --from-literal=key=$(openssl rand -hex 32)
run() {   # name, next service, extra env lines
  kubectl apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata: {name: $1, labels: {app: $1}}
spec:
  containers:
  - name: c
    image: python:3.12-slim
    command: ["python3", "/app/shop.py"]
    env:
    - {name: NAME, value: "$1"}
    - {name: DOWNSTREAM, value: "$2"}
    - {name: ISSUER_N, valueFrom: {configMapKeyRef: {name: shop, key: issuer-n}}}
$3
    volumeMounts: [{name: app, mountPath: /app}]
  volumes: [{name: app, configMap: {name: shop}}]
---
apiVersion: v1
kind: Service
metadata: {name: $1}
spec:
  selector: {app: $1}
  ports: [{port: 8080}]
EOF
}
run gateway checkout '    - {name: PSEUDONYM_KEY, valueFrom: {secretKeyRef: {name: pseudonym, key: key}}}'
run checkout payments ''
run payments '' '    - {name: CHECK_TOKEN, value: "true"}
    - {name: MSG, value: "charged card"}'
kubectl run client --image=nicolaka/netshoot -- sleep 3600
kubectl wait --for=condition=Ready pod --all --timeout=180s
```

The issuer's modulus goes into a ConfigMap as `issuer-n` (and reaches the Pods as `ISSUER_N`), because it's public. The pseudonym key goes into a Secret, and only `gateway` reads it. Outside the lab that key comes from 1Password or another outside store (Act X 11), never from a file in Git.

### The double charge

Reproduce the ticket. The customer's browser sends the same checkout twice, and a report job charges once:

```bash
# [mac]
for i in 1 2; do kubectl exec client -- curl -s -H "Authorization: Bearer $ANA" gateway:8080; done
kubectl exec client -- curl -s -H "Authorization: Bearer $JOB" gateway:8080
kubectl logs payments
```

```
served
served
served
{"trace_id": "22c619b57a1c53a324a91f6b696d32bb", "enduser.id": "13e21360230cba68", "client.id": "shop-web", "msg": "charged card"}
{"trace_id": "728c45cf90ad0c4a573e4c01da637ece", "enduser.id": "13e21360230cba68", "client.id": "shop-web", "msg": "charged card"}
{"trace_id": "13213f860b32d92e027ab93183dbb4cf", "enduser.id": "c1ee14979837daac", "client.id": "report-job", "msg": "charged card"}
```

`payments` never saw a customer number, but every line it wrote says whose charge it was. Two charges carry the same `enduser.id`, through `shop-web`. The third belongs to someone else and came through `report-job`.

Now answer support. Support doesn't search for "4471", because the stores only hold pseudonyms. So compute 4471's pseudonym with the key, and ask Tempo for every trace with a span carrying it. The query is **TraceQL**, as in lesson 06b.

```bash
# [mac]
sleep 15   # Tempo makes new spans searchable within a few seconds
KEY=$(kubectl get secret pseudonym -o jsonpath='{.data.key}' | base64 -d)
P=$(python3 -c "import hmac,hashlib,sys; print(hmac.new(sys.argv[1].encode(), b'4471', hashlib.sha256).hexdigest()[:16])" $KEY)
echo $P
kubectl exec client -- curl -s -G tempo:3200/api/search --data-urlencode "q={ span.enduser.id = \"$P\" }" \
  | python3 -c "import json,sys; [print(t['traceID'], t['rootServiceName']) for t in json.load(sys.stdin)['traces']]"
```

```
13e21360230cba68
728c45cf90ad0c4a573e4c01da637ece gateway
22c619b57a1c53a324a91f6b696d32bb gateway
```

**Two traces, each with its own root at `gateway`.** Two separate requests arrived at the front door. So this is not a retry inside the shop, because a retry would sit inside one trace. The customer's side sent the checkout twice. That's an answer for support, and a bug for the web team (the button should ignore a second click), and neither shows without identity on the spans.

The gateway wrote the identity down once. Later hops copy it only because the copy is cheap, and it makes each log line searchable on its own. If `payments` had dropped `baggage`, its span would still share the trace ID with the gateway's span, which has the identity. **The trace ID is the join key. Baggage is a convenience.**

### Forge it

Baggage is a header, and anyone who can reach a Pod can send headers. Skip the gateway and call `checkout` directly, claiming to be customer 4471:

```bash
# [mac]
kubectl exec client -- curl -s -H "baggage: enduser.id=$P,client.id=shop-web" checkout:8080
kubectl logs checkout --tail=1
kubectl logs payments --tail=1
```

```
payments said 401
{"trace_id": "3a7b49cdc73c5ed833be732486bf9283", "enduser.id": "13e21360230cba68", "client.id": "shop-web", "msg": "payments said 401"}
{"trace_id": "3a7b49cdc73c5ed833be732486bf9283", "msg": "refused: no token"}
```

`checkout` wrote the lie into its log as if it were true: it has no way to tell. `payments` refused, because it didn't trust the label. It asked for the token, and there was none. That answers (b): nothing stops the forgery except a program that checks a proof.

**Use the label to search. Use the proof to decide.** A service that makes a decision, such as charging a card or showing an account, must verify the token or the caller's certificate itself (lesson 06e). It must never trust `baggage`.

### Why HMAC, and not a plain hash

A plain SHA-256 of the customer number looks safe, because nobody can reverse SHA-256. But nobody needs to. Customer numbers come from a small set, so you can hash every possible one and look the answer up:

```bash
# [mac]
python3 - <<'EOF'
import hashlib, time
t = time.time()
table = {hashlib.sha256(str(n).encode()).hexdigest()[:16]: n   # every customer number up to six digits
         for n in range(1_000_000)}
print(f"{len(table):,} pseudonyms computed in {time.time() - t:.2f} s")
print("customer", table[hashlib.sha256(b"4471").hexdigest()[:16]])
EOF
```

```
1,000,000 pseudonyms computed in 0.38 s
customer 4471
```

**Under half a second** to undo every unkeyed pseudonym there could ever be. That answers (c). Under the General Data Protection Regulation (GDPR), both are still personal data, because whoever holds the key can link them back to a person. The difference is that the HMAC is *pseudonymised* data: it can't be recomputed without `KEY`, so nobody without the key can build that table. A plain hash protects nothing. Two more things follow from holding the key:

- **Whoever holds the key can look someone up.** Support could search for 4471 above only because it could read the Secret. That's an access decision, so make it on purpose.
- **Forgetting is a key decision too.** Rotate the key and *every* old pseudonym stops matching anyone, without rewriting a single stored trace. That forgets everyone at once. Forgetting one person would need one key per person, deleted on request. Most teams pair one rotating key with a fixed retention period in Tempo and Loki, written down.

Keep the pseudonym out of metric labels. One label value per customer is the cardinality bill from lesson 04b. Spans and logs are where per-request facts belong, and lesson 06b's exemplars are the bridge from a metric to them.

### What this cannot see

- **Requests that were never sampled.** At lesson 06's 1% head sampling, customer 4471's request is almost certainly not stored. To answer a ticket like this, keep every trace with an error, and everything for a short list of pseudonyms under investigation (tail sampling, lesson 06).
- **Anything before the gateway.** A request turned away before it reaches the gateway never meets a program that knows who sent it.
- **Which workload made an internal call.** Baggage says whose request it is, not which Pod is calling. That needs the mesh's certificates, in lesson 06e.

### Tear it down

```bash
# [mac]
kubectl delete pod gateway checkout payments client tempo
kubectl delete service gateway checkout payments tempo
kubectl delete configmap shop tempo
kubectl delete secret pseudonym
cd .. && rm -rf whose
kubectl get all
```

Only `service/kubernetes` should be left.

> **Check yourself**
>
> 1. Why is the gateway the only Pod that can turn a request into an identity?
> 2. `payments` drops `baggage`. Can you still find its spans for customer 4471? How?
> 3. Two traces, each with its own root at the gateway, carry the same pseudonym. Why does that rule out a retry inside the shop?
> 4. Why did `checkout` log a forged identity while `payments` refused it?
> 5. Why does a SHA-256 of a customer number protect nothing, while an HMAC with a key makes it pseudonymised?

> **You understand this when you can** say which program in a request chain knows the caller and why; carry an identity to every hop and search traces by it; show a forged identity being believed by one service and refused by another; and explain why the pseudonym must be keyed, who may hold the key, and why it never goes on a metric label.

**New words:** baggage · end-user identity · pseudonym

**Not in this lesson:** the Collector processors that delete an attribute before it is stored; Keycloak as the real issuer (Act IX 05); the OpenTelemetry libraries' own baggage handling, which does what `shop.py` does by hand.

**Where you are now:** every span and log line in a request can say whose request it was without storing who they are, and you know which field may be trusted for what.

**Which raises:** the gateway could read the token because the request reached it in plain text. Outside the lab, every one of these hops would be encrypted. **What can you still see of a request you can't decrypt, and from where?**

---

↑ **[Act XI overview](README.md)** · Prev: **[One request across three signals](06b-one-request-three-signals.md)** · Next: **[What the wire still tells you](06d-what-the-wire-still-tells-you.md)** →
