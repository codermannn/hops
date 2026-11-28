# Plan — one request, one identity, and traffic you cannot read (Acts XI and XII)

Five lessons, written when the reader reaches Act XI (and XII for the last one). Status: **built** (2026-11-28) as XI 06b, 06c, 06d, 06e and the
supporting page `levels.md`; E was built as XII 02b. Each lesson is one idea, about 1,500–2,000 words,
in the course shape: the use case is the wall → by hand → *Predict first* → look → the cluster's way →
tear down → *Check yourself* → *You understand this when…* → **New words** (at most five) →
**Where you are now**.

The question the five answer together: **a request reaches Pod A, A calls Pod B, and afterwards
someone asks "show me everything this one user, or this one machine, caused".** Then: what can you
still see when every hop is encrypted?

## How it teaches (first principles, same as the rest of the course)

| Rule | What it means here |
|---|---|
| Build it before naming it | A span is a JSON line you write; a trace store is a file you `grep`; a collector is a pipe. Tempo, the OpenTelemetry (OTel) Collector and Istio arrive last, as "the same thing, made for you" |
| Map first (pattern 1) | Each lesson opens with the table of look-alikes: the four identities, the two headers, the five places to stand on an encrypted connection |
| Who writes it, where it lives, who reads it (pattern 2) | Every identity field is traced to the program that wrote it and the one that trusts it |
| Real output (pattern 3) | Every output quoted from a run: scratch on `dbglab`, the final run on `netlab` |
| Recall, don't assume | Each lesson reuses something built earlier: lesson 06's three services, Act VIII's HMAC and key exchange, Act IX's token check, Act V 08b's debug container, Act X 09b's mesh |
| Measure the cost | Every choice has a number: brute-forcing an unkeyed hash, bytes per span, the latency of a sidecar, how many traces sampling throws away |

## The map the reader carries through all five

```
 person (JWT from Keycloak)  or  machine (client-credentials token)
   │  Authorization: Bearer <token>             ← proves WHO (end user / client)
   ▼
 Gateway ── verifies the token, starts the trace
   │  traceparent: 00-<trace-id>-<span-id>-01    ← links the hops (lesson 06)
   │  baggage:     enduser.id=<pseudonym>        ← a label, NOT a proof
   ▼      mTLS between proxies                   ← proves WHICH WORKLOAD (SPIFFE ID)
 Pod A ── span { trace-id, enduser.id, ... }
   ▼
 Pod B ── span { trace-id, enduser.id, caller=spiffe://…/sa/a }
   │
   └─ every span → collector → trace store → query by trace-id or by enduser.id
```

| Identity | Example | Who proves it | Where it is recorded |
|---|---|---|---|
| End user | `sub` in the JWT | the identity provider's signature (Act IX 04) | the root span, once; copied in `baggage` |
| Calling program outside | `client_id` / `azp` in a client-credentials token | the same signature | the root span |
| Calling workload inside | `spiffe://cluster.local/ns/shop/sa/a` | the mesh's mTLS certificate (Act X 09b) | the receiving proxy's span and access log |
| Source IP | `10.244.1.7` | nobody: SNAT rewrites it (Act V) | flow logs; **not** an identity |

---

## The lessons

### A · XI 06b — One request across three signals *(already planned; this plan fixes its by-hand half)*

*Wall:* the metric says checkout is slow, the log says nothing, the trace is somewhere else.
*By hand:* lesson 06's three services now write each span as one JSON line (`trace_id`, `span_id`,
`parent_id`, `start`, `end`, `attributes`) and POST it to a ten-line receiver that appends to a file.
`grep <trace-id> spans.jsonl` *is* a trace store; sorting by `start` and indenting by `parent_id`
*is* the waterfall. *Predict first:* how many lines for one request across three services, and what
links them? *The cluster's way:* the OTel Collector (receive → process → export, the same pipe with
retries and batching), Tempo as the file with an index, an exemplar linking a Prometheus latency
bucket to one trace ID, a Loki log line with `trace_id` that jumps to it. *New words:* span store,
collector pipeline, exemplar.

### B · XI 06c — Whose request was it *(new)*

*Wall:* support ticket — "customer 4471 was charged twice at 14:02". Payments (Pod B) logged two
charges with no customer on them; the traces exist but nobody can find the right one.

1. **Map first.** The identity table above; why the source IP is not an identity (Act V's SNAT,
   measured again in one `tcpdump` line).
2. **By hand, the user.** A small gateway (a proxy in front of A) verifies the JWT exactly as Act IX
   04 did, writes `enduser.id` into the root span, and adds `baggage: enduser.id=…`. A copies
   `traceparent` and `baggage` onward; B writes both into its span and its log line.
3. **Predict first:** B forwards `traceparent` but drops `baggage`. Can you still find B's span by
   user? (Yes: the user is recorded once, on the root span, and the trace ID is the join key.
   `baggage` only saves B's own logs and metrics the join.) Then: B drops `traceparent` — lesson 06's
   two traces again, and now B's has no user at all.
4. **Forge it.** `curl` B directly with `baggage: enduser.id=someone-else`; B logs the lie. Baggage is
   a label anyone can write. The fix is the proof: B checks the forwarded JWT itself, or the mesh's
   peer identity, and the forged call is refused. *Observe with the label, authorise with the proof.*
5. **The machine.** Repeat with a client-credentials token (Act IX 05): `client_id` instead of `sub`,
   with `enduser.type=machine`. Then turn on the mesh from Act X 09b: B's proxy records A's SPIFFE ID
   on every inbound call (read from the `x-forwarded-client-cert` header the proxy passes to the app —
   verify first).
6. **Personal data (GDPR).** A customer number in a span is personal data. Pseudonymise before it
   is stored:
   - *Predict first:* hash it with SHA-256 — safe? Measure brute force: every 6-digit customer
     number hashed in a shell loop takes seconds, so an unkeyed hash is reversible by guessing (Act
     VIII 01).
   - Use HMAC with a key (Act VIII 02). The key lives in an environment variable from 1Password,
     never in the span or the image. Rotating or deleting the key is how a user is forgotten without
     rewriting the trace store.
   - Never a metric label (Act XI 04b: one label per user is cardinality you cannot afford); spans
     and logs only, with exemplars as the bridge.
7. **The cluster's way.** Istio `RequestAuthentication` verifies the JWT and can copy a claim into a
   header (`outputClaimToHeaders` — verify first); the OTel SDK's baggage propagator; the Collector
   drops raw emails and names (`attributes`/`transform` processors); Tempo's TraceQL finds every
   trace for one pseudonym: `{ span.enduser.id = "…" }`. Retention: a fixed number of days in Tempo
   and Loki, written down.
8. **Sampling.** Lesson 06's arithmetic, applied: at 1% head sampling, customer 4471's request is
   almost certainly gone. Tail sampling keeps errors, slow traces, and any pseudonym on a short
   "under investigation" list.

*Check yourself:* which field would you trust for authorisation, and which for search? Why is
`enduser.id` on the root span enough? Why HMAC and not SHA-256? *New words:* baggage, end-user
identity, pseudonymisation, join key.

### C · XI 06d — What the wire still tells you *(new)*

*Wall:* payments calls an outside card provider over HTTPS. Some calls hang for 30 seconds. The
team's `tcpdump` shows only `Application Data` records, and they conclude "we cannot see anything".

1. **Map first — where the plaintext exists.**

   ```
    app memory ──► TLS library ──► kernel socket ──► wire
    plaintext      encrypts here   ciphertext        ciphertext
   ```

   | Where you stand | What you see | What you need | Lesson |
   |---|---|---|---|
   | On the wire | addresses, ports, SNI, sizes, timing | a place on the path | this one |
   | At the client, with its key log | everything | the client's cooperation | this one |
   | At the terminator (gateway, sidecar) | everything | to be the endpoint | E |
   | Inside the process, before encryption | everything | root on the node | F (Act XII) |
   | In the middle, with a trusted CA | everything, until pinning or mTLS | the client to trust you | this one, briefly |

2. **By hand, the wire.** `tcpdump` a TLS 1.3 request from a debug container (Act V 08b). *Predict
   first:* can you read the host name? The path? The status code? The server's certificate? (Host:
   yes, the SNI in the `ClientHello` is in the clear, Act VIII 06. Path and status: no. Certificate:
   no in TLS 1.3, yes in TLS 1.2 — show both.) Then read the 30-second hang from timing alone:
   SYN → SYN-ACK → ClientHello → ServerHello → … → the gap. The wire says *where* it stalls without
   one byte of plaintext. Note ECH (Encrypted Client Hello) as the thing that hides SNI next.
3. **By hand, the key log.** `SSLKEYLOGFILE=… curl https://…` writes the session secrets; `tshark
   -o tls.keylog_file:…` turns the same capture into readable HTTP. Tie to Act VIII 04: whoever holds
   the session key reads the session, so a key log *is* a plaintext copy. Dev only; it is a secret
   and its contents are personal data.
4. **Briefly, the middle.** A proxy with its own CA works only if the client trusts that CA; it fails
   against certificate pinning and against mTLS (the client certificate cannot be forged). This is
   how corporate TLS inspection works, and why it does not work inside a mesh.
5. **The cluster's way.** Flow logs built from metadata: Hubble (Act V, Act X 09) labels each flow
   by workload instead of by IP, with no decryption. RED from flows: rate and errors from connection
   resets and timing, not from HTTP status.

*New words:* SNI, key log, TLS inspection.

### D · XI 06e — Where the plaintext lives in a mesh *(new)*

*Wall:* "we turned on strict mTLS and lost our eyes": the node `tcpdump` that found last month's
bug now shows ciphertext between every Pod.

1. **Predict first:** with a sidecar, where in the Pod is the traffic still plaintext? (On loopback,
   between the app and its own proxy, Act IV 03e.)
2. **By hand.** Node `tcpdump`: ciphertext (Act X 09). Then `kubectl debug --target` into B's Pod
   (Act V 08b): the debug container shares the Pod's network namespace, so `tcpdump -i lo` shows the
   plaintext HTTP between B's sidecar and B. The same tool, one interface over.
3. **The terminator as the observer.** The receiving proxy decrypted the call, so it can report it:
   its access log (method, path, status, duration, and the peer's SPIFFE ID), its metrics (Act X
   09b's mesh metrics), and its own span joined to the trace from lesson B. This is the production
   answer: observe where the connection legitimately ends, not on the wire.
4. **What it costs.** That loopback view is available to anyone who may `kubectl debug` the Pod.
   Act X 03b's guards and Act V 08d's node debug are now an observability control: who may stand
   where decides who may read what.
5. **TLS 1.3 and identity.** On the wire, the client certificate is encrypted, so a wire watcher
   cannot see the SPIFFE ID; only the terminator can. Identity is visible exactly where it is
   verified.

*New words:* terminator, loopback capture, access log.

### E · XII 05b — Reading it before it is encrypted *(new; Act XII, after 05)*

*Wall:* a third-party agent in a vendor image talks TLS to something; there is no sidecar, no key
log, and the vendor will not help.

1. **Map first.** The plaintext exists for a moment in the process's memory, as the argument to the
   TLS library's write function (`SSL_write`) and the result of its read function (`SSL_read`).
2. **By hand.** A `bpftrace` uprobe on `libssl`'s `SSL_write` prints the buffer: the HTTP request,
   with no key and no restart (Act XII 01's probe points; 05's uprobe).
3. **Predict first:** does it work on a Go binary? On Envoy? (No to both, as written: Go's
   `crypto/tls` and Envoy's BoringSSL are compiled in, so there is no `libssl` to probe. Tools like
   Beyla and Pixie carry per-runtime probes for exactly this.)
4. **What it costs.** It needs root and `CAP_BPF` on the node (Act X 01, Act XII 06): the same "place
   to stand" Act X 09 warned about. Anyone with a privileged node debug Pod can read every TLS
   connection on that node. Encryption protects the wire, not the node.

*New words:* none beyond Act XII's (uprobe is introduced in XII 05); this lesson applies it.

---

## Where they sit

| Lesson | After | Needs |
|---|---|---|
| A · XI 06b | XI 06 | trace, scrape, log shipping |
| B · XI 06c | XI 06b | JWT and token verification (IX 03–05), HMAC (VIII 02), mesh identity (X 09b), cardinality (XI 04b) |
| C · XI 06d | XI 06c | TLS handshake (VIII 06), key exchange (VIII 04), ephemeral container (V 08b) |
| D · XI 06e | XI 06d | sidecar (IV 03e), mesh (X 09b), Pod-to-Pod encryption (X 09), debugging guards (X 03b) |
| E · XII 05b | XII 05 | uprobe, capabilities (X 01), the limits (XII 06 names them) |

The capstone's observability phase (6) gets B's identity on spans and D's access logs; phase 9 gets E.

## Verify first, on `dbglab`, before writing

- Istio passes `x-forwarded-client-cert` with the caller's SPIFFE ID to the app, and in which format.
- `RequestAuthentication` `outputClaimToHeaders` exists and works in the Istio version in use.
- Which OTel Collector processors can hash an attribute, and whether any can do a *keyed* hash (if
  not, HMAC happens in the gateway, which is the better place anyway: the key stays in one program).
- Current semantic-convention name for the user attribute (`enduser.id` vs `user.id`).
- TraceQL syntax in the Tempo version in use.
- `netshoot` has `tshark`, and its `curl` honours `SSLKEYLOGFILE`.
- TLS 1.3 vs 1.2 certificate visibility, captured for real.
- `bpftrace` uprobes run inside a kind node on Docker Desktop's kernel (already on Act XII's list),
  and the `libssl` path in the target image.

## Updates that go with them (after approval)

- `data/curriculum.json`: add B–E to `planned` with their `use_case`, `teaches`, `needs`; update A.
- `docs/journey-map.md`: add them to 7.8's and 7.10's planned lists.
- `docs/capstone-plan.md`: phase 6 and 9 rows.
