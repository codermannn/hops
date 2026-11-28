# One request across three signals

Lesson 06 proved a trace is one header, but it never stored a trace anywhere. Its three services printed their `traceparent` to their own logs, and you read the three logs side by side. That works for three Pods and one request. It does not work at 2 p.m. on a busy day.

Here is the situation this lesson is for. The checkout team says checkout is slow. The latency graph agrees: the 99th percentile (p99) is close to a second. The logs of the front service show nothing wrong. Somewhere there are traces, but nobody knows which of the thousands of requests to look at. Three signals all say something about the same slow requests, and none of them points at the others.

> **Predict first —** commit to an answer for each.
> **(a)** Three services handle one request, and each one sends its span somewhere when it finishes. In what order do the three spans arrive?
> **(b)** A metric is a count. It threw the individual requests away. What is the smallest thing you could add to the metric so it can point at one slow request?
> **(c)** You have found a slow trace. What has to be true of the application's log lines for you to find the log lines of that same request?

### The map: three signals, one shared field

| Signal | Where it lives in this lesson | What it keeps | Field that joins it to the others |
|---|---|---|---|
| Metric | Prometheus | how many requests were slow, per bucket | an exemplar's `trace_id` |
| Trace | Tempo | each hop's start, end and parent | `traceId` |
| Log line | the Pod's log | what one service said | `trace_id`, if the app writes it |

**The trace ID is the join key.** It is the same 32 hex characters that lesson 06 watched pass from hop to hop. Every signal that records it can be joined to every other one. A signal that doesn't record it can't be.

Two new programs appear in this lesson. The **OpenTelemetry Collector** receives spans and passes them on. **Tempo** stores spans and finds them again. Before running either, you build both by hand, so that each is a thing you already understand when it arrives. The whole lesson, in one picture:

```
 first:  svc-a, svc-b, svc-c ──POST span──► "spans" ──► store.py ──► /tmp/spans.jsonl
 then:   svc-a, svc-b, svc-c ──POST span──► "spans" ──► Collector ──► Tempo
         (the services don't change; only what stands behind the name does)

 the incident, three jumps on one trace ID:
   latency graph ──exemplar──► trace in Tempo ──trace_id──► svc-b's log line
```

### The bench

The same two-node `netlab` cluster as the rest of the act:

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act11.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
mkdir -p signals && cd signals
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse, so the commands work a second time.) Lines that only say an object was `created` are left out of the outputs below.

### A span is a JSON object you can POST

A **span** is one hop's record of its own work: which trace it belongs to, its own ID, its parent's ID, and when it started and ended. Lesson 06's services only printed the header. These ones also send a span when they finish.

First, the store. It is eleven lines: it accepts a POST and appends the body to a file, one span per line.

```bash
# [mac]
cat >| store.py <<'EOF'
import http.server

class Store(http.server.BaseHTTPRequestHandler):
    def do_POST(self):                       # each finished span arrives as one POST
        body = self.rfile.read(int(self.headers["Content-Length"]))
        with open("/tmp/spans.jsonl", "ab") as f:
            f.write(body + b"\n")            # one span per line, nothing else
        self.send_response(200); self.end_headers()
    def log_message(self, *a): pass

http.server.HTTPServer(("0.0.0.0", 4318), Store).serve_forever()
EOF
```

`store.py` accepts a POST to any path on port 4318. The services will POST to `/v1/traces` (it's set in their Pod spec below). That port and path are not arbitrary: they are where the real Collector listens, which matters later.

Now the service. It is lesson 06's script with three additions:

- It sends its span to `$SPANS` when it finishes.
- It writes the trace ID into every log line.
- It counts its own latency in a histogram (lesson 03), keeping one trace ID per bucket.

`SLOW` is the share of requests that take an extra 0.8 seconds, which stands in for a cache miss.

```bash
# [mac]
cat >| svc.py <<'EOF'
import http.server, urllib.request, os, secrets, time, json, random

NAME = os.environ["NAME"]
DOWNSTREAM = os.environ.get("DOWNSTREAM", "")
SPANS = os.environ.get("SPANS", "")          # where to POST each finished span
SLOW = float(os.environ.get("SLOW") or 0)   # share of requests that take 0.8 s

def send_span(trace_id, span_id, parent, start, end, status):
    span = {"traceId": trace_id, "spanId": span_id, "parentSpanId": parent,
            "name": f"GET {NAME}", "kind": 2,
            "startTimeUnixNano": str(start), "endTimeUnixNano": str(end),
            "attributes": [{"key": "http.response.status_code", "value": {"intValue": status}}]}
    body = {"resourceSpans": [{"resource": {"attributes": [
              {"key": "service.name", "value": {"stringValue": NAME}}]},
            "scopeSpans": [{"spans": [span]}]}]}
    req = urllib.request.Request(SPANS, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=2).read()

BUCKETS = [0.1, 0.5, 1.0, float("inf")]
counts = [0] * len(BUCKETS)          # how many requests fell at or under each edge
exemplar = [None] * len(BUCKETS)     # the last trace ID seen in each bucket
total, count = 0.0, 0

def observe(seconds, trace_id):
    global total, count
    total += seconds; count += 1
    for i, edge in enumerate(BUCKETS):
        if seconds <= edge:
            counts[i] += 1
    first = next(i for i, edge in enumerate(BUCKETS) if seconds <= edge)
    exemplar[first] = (trace_id, seconds, time.time())

def metrics():
    out = ["# TYPE request_seconds histogram"]
    for i, edge in enumerate(BUCKETS):
        le = "+Inf" if edge == float("inf") else str(edge)
        line = f'request_seconds_bucket{{le="{le}"}} {counts[i]}'
        if exemplar[i]:
            t, v, ts = exemplar[i]
            line += f' # {{trace_id="{t}"}} {v:.3f} {ts:.3f}'
        out.append(line)
    out += [f"request_seconds_sum {total}", f"request_seconds_count {count}", "# EOF"]
    return ("\n".join(out) + "\n").encode()

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/metrics":
            self.send_response(200)
            self.send_header("Content-Type", "application/openmetrics-text; version=1.0.0")
            self.end_headers(); self.wfile.write(metrics()); return
        start = time.time_ns()
        incoming = self.headers.get("traceparent")
        if incoming:
            _, trace_id, parent, _ = incoming.split("-")
        else:
            trace_id, parent = secrets.token_hex(16), ""
        span_id = secrets.token_hex(8)
        if random.random() < SLOW:
            print(json.dumps({"trace_id": trace_id, "msg": "cache miss, reading from disk"}), flush=True)
            time.sleep(0.8)
        if DOWNSTREAM:
            req = urllib.request.Request(f"http://{DOWNSTREAM}:8080/",
                headers={"traceparent": f"00-{trace_id}-{span_id}-01"})
            urllib.request.urlopen(req, timeout=5).read()
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok\n")
        end = time.time_ns()
        print(json.dumps({"trace_id": trace_id, "msg": "served", "ms": (end - start) // 10**6}), flush=True)
        observe((end - start) / 1e9, trace_id)
        if SPANS:
            send_span(trace_id, span_id, parent, start, end, 200)
    def log_message(self, *a): pass

http.server.ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
EOF
```

One change from lesson 06 is worth reading closely. Here a service makes **its own** span ID, and sends that ID onward as the parent in the `traceparent` it forwards. So the next hop's span records "my parent is the span that called me". That one field is what turns three separate records into a tree.

Put both scripts in a ConfigMap and start the store, three services and a client. The `run` function writes one Pod and its Service. Its five arguments are the name, the script, the port, the next service to call, and the share of slow requests. Only `svc-b` is slow, one request in five:

```bash
# [mac]
kubectl create configmap tracer --from-file=svc.py --from-file=store.py
run() {   # name, script, port, downstream, share of slow requests
  kubectl apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata: {name: $1, labels: {app: $1}}
spec:
  containers:
  - name: c
    image: python:3.12-slim
    command: ["python3", "/app/$2"]
    env:
    - {name: NAME, value: "$1"}
    - {name: DOWNSTREAM, value: "$4"}
    - {name: SLOW, value: "$5"}
    - {name: SPANS, value: "http://spans:4318/v1/traces"}
    volumeMounts: [{name: app, mountPath: /app}]
  volumes: [{name: app, configMap: {name: tracer}}]
---
apiVersion: v1
kind: Service
metadata: {name: $1}
spec:
  selector: {app: $1}
  ports: [{port: $3}]
EOF
}
run spans store.py 4318
run svc-a svc.py 8080 svc-b
run svc-b svc.py 8080 svc-c 0.2
run svc-c svc.py 8080
kubectl run client --image=python:3.12-slim -- sleep 3600
kubectl wait --for=condition=Ready pod --all --timeout=180s
```

Every service sends its spans to the name `spans`. Remember that name, because later in the lesson you will change what stands behind it. Now send one request, and look at what the store received:

```bash
# [mac]
hit() { kubectl exec client -- python3 -c "
import urllib.request
for i in range($1): urllib.request.urlopen('http://svc-a:8080/').read()"; }
hit 1
kubectl exec spans -- wc -l /tmp/spans.jsonl
kubectl exec spans -- head -1 /tmp/spans.jsonl | python3 -m json.tool
```

```
3 /tmp/spans.jsonl
{
    "resourceSpans": [
        {
            "resource": {
                "attributes": [
                    {
                        "key": "service.name",
                        "value": {
                            "stringValue": "svc-c"
                        }
                    }
                ]
            },
            "scopeSpans": [
                {
                    "spans": [
                        {
                            "traceId": "158477bf6f37d6ec109e28fb0efbc14e",
                            "spanId": "a5929b0dca6b7f6f",
                            "parentSpanId": "3eb9ac0593762182",
                            "name": "GET svc-c",
                            "kind": 2,
                            "startTimeUnixNano": "1795821675213999549",
                            "endTimeUnixNano": "1795821675214380090",
                            "attributes": [
                                {
                                    "key": "http.response.status_code",
                                    "value": {
                                        "intValue": 200
                                    }
                                }
                            ]
                        }
                    ]
                }
            ]
        }
    ]
}
```

Three lines for one request: one span per hop. **The first line is from `svc-c`, the last service called.** That answers (a). Each service sends its span when it *finishes*, and the innermost call finishes first. So spans arrive in reverse order, from different Pods, at different moments. A trace store has to collect them and put them back together. It can't simply read them in the order they came.

`kind: 2` means a server span, the side that received the call. The nesting (`resourceSpans`, `scopeSpans`, `spans`) is **OTLP**, the OpenTelemetry Protocol that lesson 06 described in one paragraph. You have just written it by hand, as plain JSON over HTTP.

Now read the three lines as a tree. This prints each span's service, trace ID, own ID, parent ID and duration:

```bash
# [mac]
kubectl exec spans -- python3 -c "
import json
for line in open('/tmp/spans.jsonl'):
    r = json.loads(line)['resourceSpans'][0]
    s = r['scopeSpans'][0]['spans'][0]
    ms = (int(s['endTimeUnixNano']) - int(s['startTimeUnixNano'])) // 10**6
    print(r['resource']['attributes'][0]['value']['stringValue'], s['traceId'], s['spanId'], s['parentSpanId'] or '-', ms, 'ms')"
```

```
svc-c 158477bf6f37d6ec109e28fb0efbc14e a5929b0dca6b7f6f 3eb9ac0593762182 0 ms
svc-b 158477bf6f37d6ec109e28fb0efbc14e 3eb9ac0593762182 edf475e9961e1abe 20 ms
svc-a 158477bf6f37d6ec109e28fb0efbc14e edf475e9961e1abe - 31 ms
```

Follow the IDs upward. `svc-c`'s parent is `3eb9…`, which is `svc-b`'s own ID. `svc-b`'s parent is `edf4…`, which is `svc-a`'s. `svc-a` has no parent (`-`), so it is the **root span**, where the trace began. One file, one `grep` for the trace ID, and a sort by parent: that is a trace store. The waterfall chart a tracing UI draws is these three lines, indented by parent and drawn to scale by duration.

### The cluster's way: the same POST, a different program behind the name

Your store has two problems. It forgets everything when its Pod goes (lesson 01's problem again), and finding one trace means reading every line. So replace it, and change nothing in the services.

The Collector listens on the same port and path as `store.py`, and passes the spans on to Tempo. The Collector Pod carries the label `app: spans`, so the existing `spans` Service now selects it instead.

```bash
# [mac]
cat >| tracing.yaml <<'EOF'
apiVersion: v1
kind: ConfigMap
metadata: {name: tracing}
data:
  collector.yaml: |
    receivers:
      otlp:
        protocols:
          http: {endpoint: "0.0.0.0:4318"}   # the same port and path store.py answered
    processors:
      batch: {timeout: 1s}                   # send spans on in groups, at least once a second
    exporters:
      otlp:
        endpoint: tempo:4317
        tls: {insecure: true}                # plain gRPC inside the lab
    service:
      pipelines:
        traces: {receivers: [otlp], processors: [batch], exporters: [otlp]}
  tempo.yaml: |
    server: {http_listen_port: 3200}
    distributor:
      receivers:
        otlp:
          protocols:
            grpc: {endpoint: "0.0.0.0:4317"}
    storage:
      trace:
        backend: local                       # files on disk, like spans.jsonl
        local: {path: /var/tempo/traces}
        wal: {path: /var/tempo/wal}
---
apiVersion: v1
kind: Pod
metadata: {name: collector, labels: {app: spans}}   # the label the spans Service selects
spec:
  containers:
  - name: c
    image: otel/opentelemetry-collector-contrib:0.162.0
    args: ["--config=/etc/tracing/collector.yaml"]
    volumeMounts: [{name: conf, mountPath: /etc/tracing}]
  volumes: [{name: conf, configMap: {name: tracing}}]
---
apiVersion: v1
kind: Pod
metadata: {name: tempo, labels: {app: tempo}}
spec:
  containers:
  - name: c
    image: grafana/tempo:2.6.1
    args: ["-config.file=/etc/tracing/tempo.yaml"]
    volumeMounts: [{name: conf, mountPath: /etc/tracing}, {name: data, mountPath: /var/tempo}]
  volumes: [{name: conf, configMap: {name: tracing}}, {name: data, emptyDir: {}}]
---
apiVersion: v1
kind: Service
metadata: {name: tempo}
spec:
  selector: {app: tempo}
  ports: [{name: otlp, port: 4317}, {name: query, port: 3200}]
EOF
kubectl delete pod spans
kubectl apply -f tracing.yaml
kubectl wait --for=condition=Ready pod/collector pod/tempo --timeout=180s
```

The Collector's configuration is three steps in a row: **receive** (OTLP over HTTP), **process** (`batch`), **export** (OTLP over gRPC, a remote-call protocol that runs over HTTP/2 and carries the same format as binary, to Tempo). That pipeline is the whole Collector. Every feature it has is another receiver, processor or exporter added to that line.

Tempo's `wal` is a write-ahead log. Tempo writes incoming spans there first, then packs them into blocks it can search. Now send fifty requests and ask Tempo for the slow ones. The `sleep 5` gives the Collector's one-second batch, and Tempo, time to store them. `{ duration > 500ms }` is **TraceQL**, Tempo's query language: "traces that contain a span longer than half a second".

```bash
# [mac]
hit 50
sleep 5
kubectl exec client -- python3 -c "
import json, urllib.request, urllib.parse
q = urllib.parse.quote('{ duration > 500ms }')
for t in json.load(urllib.request.urlopen('http://tempo:3200/api/search?q=' + q))['traces'][:3]:
    print(t['traceID'], t['rootServiceName'], t['durationMs'], 'ms')"
```

```
79f1c1dd778b568aaae872730e855958 svc-a 807 ms
df123763f8ed829fd580e814ddf92583 svc-a 807 ms
9d4f90dc95ac4502d745be6c53b670e8 svc-a 807 ms
```

The services sent the same POST as before, and nothing in them changed. What changed is the program behind the name `spans`. This is why lesson 06 called OTLP the part worth remembering: the format is the contract, so whatever is behind the name can be swapped.

### From a metric to one trace: the exemplar

The search above works when you already know what to ask for. The incident starts from the latency graph, though, and a histogram is only counts. Prometheus needs one extra field to get from a count back to a request.

That field is an **exemplar**: one example request attached to a bucket, written next to its count. `svc.py` already keeps the last trace ID seen in each bucket. Prometheus stores exemplars only when asked to, so start it with `--enable-feature=exemplar-storage`:

```bash
# [mac]
cat >| prom.yaml <<'EOF'
apiVersion: v1
kind: ConfigMap
metadata: {name: prom}
data:
  prometheus.yml: |
    global: {scrape_interval: 5s}
    scrape_configs:
    - job_name: svc-a
      static_configs: [{targets: ["svc-a:8080"]}]
---
apiVersion: v1
kind: Pod
metadata: {name: prom, labels: {app: prom}}
spec:
  containers:
  - name: c
    image: prom/prometheus:v3.0.1
    args: ["--config.file=/etc/prom/prometheus.yml", "--enable-feature=exemplar-storage"]
    volumeMounts: [{name: conf, mountPath: /etc/prom}]
  volumes: [{name: conf, configMap: {name: prom}}]
---
apiVersion: v1
kind: Service
metadata: {name: prom}
spec:
  selector: {app: prom}
  ports: [{port: 9090}]
EOF
kubectl apply -f prom.yaml
kubectl wait --for=condition=Ready pod/prom --timeout=180s
sleep 8; hit 50; sleep 12   # let Prometheus start, send traffic, wait for two 5-second scrapes
kubectl exec client -- python3 -c "import urllib.request; print(urllib.request.urlopen('http://svc-a:8080/metrics').read().decode())"
```

```
configmap/prom created
pod/prom created
service/prom created
pod/prom condition met
# TYPE request_seconds histogram
request_seconds_bucket{le="0.1"} 81 # {trace_id="1b08c2d409f7e2dfae98b78297399f2c"} 0.003 1795821808.267
request_seconds_bucket{le="0.5"} 81
request_seconds_bucket{le="1.0"} 101 # {trace_id="81e3436913624d1abec5f3da4541a7cd"} 0.807 1795821808.255
request_seconds_bucket{le="+Inf"} 101
request_seconds_sum 16.455586502000006
request_seconds_count 101
# EOF
```

`request_seconds_count 101` is every request `svc-a` has served: the one at the start, then fifty, then fifty. Everything after `#` on a bucket line is the exemplar: a trace ID, that request's duration, and when it happened. That answers (b). One example per bucket, and only the latest one, is enough to point from a count at a request. It is not a label on the series, so it adds no series and no cardinality (lesson 04b).

This only works in the **OpenMetrics** text format, which is why `svc.py` sends that `Content-Type` and ends with `# EOF`. The older Prometheus text format from lesson 03 has nowhere to put an exemplar.

Now follow the incident through. Start with the number on the graph, then ask Prometheus for the exemplars in the slow bucket (`le="1.0"`):

```bash
# [mac]
kubectl exec client -- python3 -c "
import json, urllib.request, urllib.parse
q = urllib.parse.quote('histogram_quantile(0.99, rate(request_seconds_bucket[1m]))')
print(json.load(urllib.request.urlopen('http://prom:9090/api/v1/query?query=' + q))['data']['result'][0]['value'][1])"
kubectl exec client -- python3 -c "
import json, time, urllib.request, urllib.parse
q = urllib.parse.quote('request_seconds_bucket{le=\"1.0\"}')
end = int(time.time())
r = json.load(urllib.request.urlopen(f'http://prom:9090/api/v1/query_exemplars?query={q}&start={end-300}&end={end}'))
for e in r['data'][0]['exemplars'][-3:]:
    print(e['labels']['trace_id'], e['value'], 's')"
```

```
0.96875
79f1c1dd778b568aaae872730e855958 0.807 s
0b61f364542ecfd4c8c1f1bc2beccaae 0.81 s
81e3436913624d1abec5f3da4541a7cd 0.807 s
```

A p99 of 0.97 seconds, and three real requests behind it. (No request took 0.97 seconds. The slow ones took about 0.81. As in lesson 03, `histogram_quantile` draws a straight line inside the 0.5–1.0 bucket, so the p99 is a point on that line.) Take the last one to Tempo and print each hop's duration:

```bash
# [mac]
T=81e3436913624d1abec5f3da4541a7cd   # one of the trace IDs above
kubectl exec client -- python3 -c "
import json, urllib.request
trace = json.load(urllib.request.urlopen('http://tempo:3200/api/traces/$T'))
for batch in trace['batches']:
    name = batch['resource']['attributes'][0]['value']['stringValue']
    for s in batch['scopeSpans'][0]['spans']:
        print(name, (int(s['endTimeUnixNano']) - int(s['startTimeUnixNano'])) // 10**6, 'ms')"
kubectl logs svc-b | grep $T
```

```
svc-c 0 ms
svc-b 804 ms
svc-a 806 ms
{"trace_id": "81e3436913624d1abec5f3da4541a7cd", "msg": "cache miss, reading from disk"}
{"trace_id": "81e3436913624d1abec5f3da4541a7cd", "msg": "served", "ms": 804}
```

`svc-a` took 806 ms, but `svc-b` took 804 of them, and `svc-c` took almost none. So the time was spent inside `svc-b`. Then `svc-b`'s own log, found by the same trace ID, says why: a cache miss.

That answers (c). The log line could be found only because `svc.py` writes `trace_id` into every line. Nothing adds it for you. If an application's logs don't carry the trace ID, the trail stops at the trace. Grafana's links from a metric to a trace and from a trace to logs make exactly these jumps for you, with these same fields. When a link in Grafana doesn't work, check whether the field was ever written.

### What this cannot see

- **One example per bucket per scrape.** Twenty slow requests in five seconds leave one exemplar. It shows you a slow request, not every slow request.
- **Only what was sent.** A service that doesn't send spans leaves a hole in the tree. A service that doesn't forward `traceparent` starts a new tree (lesson 06).
- **Only what the code records.** Every field here was written by `svc.py`. The Collector and Tempo carry spans; they never create them. Lesson 06's ceiling still holds: what happens inside a process is visible only if that process records it.

### Tear it down

```bash
# [mac]
kubectl delete pod svc-a svc-b svc-c client collector tempo prom
kubectl delete service spans svc-a svc-b svc-c tempo prom
kubectl delete configmap tracer tracing prom
cd .. && rm -rf signals
kubectl get all
```

Only `service/kubernetes` should be left.

> **Check yourself**
>
> 1. Why did `svc-c`'s span reach the store before `svc-a`'s?
> 2. Which field turns three spans into a tree, and which service writes it?
> 3. The Collector replaced `store.py` and no service changed. What made that possible?
> 4. Why doesn't an exemplar add series to Prometheus, when a `trace_id` label would?
> 5. You have a slow trace but can't find its log lines. What is the first thing to check in the application?

> **You understand this when you can** send a span by hand and read a trace as a tree of parent IDs; say what the Collector does in three steps; and follow a slow p99 to one trace and to that request's log line, naming the field that makes each jump.

**New words:** OpenTelemetry Collector · trace store · exemplar

**Not in this lesson:** Grafana's trace view (the same fields, drawn), and the Prometheus Operator's `ServiceMonitor` (the `scrape_configs` block above, made into an object).

**Where you are now:** you can join a metric, a trace and a log line through one trace ID, and you know which of those joins the application has to make possible.

**Which raises:** the support ticket that started this said checkout was slow *for one customer*. Every span above says which service did the work. **None of them says who asked.** Where in this chain does the caller's identity exist, and what would it take to carry it to `svc-b`?

---

↑ **[Act XI overview](README.md)** · Prev: **[Which request was slow](06-which-request-was-slow.md)** · Next: **[Whose request was it](06c-whose-request-was-it.md)** →
