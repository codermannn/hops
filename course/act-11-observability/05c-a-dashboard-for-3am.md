# A dashboard someone can read at 3 a.m.

Lesson 05b showed that a panel is a query, a time range and a step. It drew one panel. Real dashboards grow: someone adds a panel for each incident, copies the dashboard for each new service, and a year later there are forty panels that nobody can read quickly.

Here is the situation. You are paged at 3 a.m. The alert says "checkout errors". You open the team's dashboard and see forty panels: garbage-collection pauses, queue depths, a cache hit ratio, three graphs of the same thing with different names. You need one answer in the first minute: **is the shop broken, and if so, where?** None of the forty panels says.

> **Predict first —** commit to an answer for each.
> **(a)** Name the three numbers you would want first for a service that answers requests.
> **(b)** Are those the same three numbers you would want for a node? If not, what would you want instead?
> **(c)** The team has ten services, so the dashboard was copied ten times. A query needs fixing. How many places must change, and how would you make that one?
> **(d)** Someone fixes a panel in Grafana's web page at 3 a.m. Where is that fix stored, and who will ever review it?

### The map: two short checklists

There are two kinds of thing to watch, and each has a three-letter checklist:

| Checklist | For | The three numbers |
|---|---|---|
| **RED** | anything that answers requests (a service) | **R**ate: requests per second · **E**rrors: share failing · **D**uration: how long they take |
| **USE** | anything that has capacity (a node, a disk, a link) | **U**tilisation: how busy · **S**aturation: how much work is waiting · **E**rrors: how many failures |

RED answers "are users being served?". USE answers "is something running out?". Put RED for each service on the first row, USE for the nodes below it, and answer (a) and (b) in the first minute. Everything else belongs on a second dashboard you open only after this one has told you where to look.

### The bench

The same `netlab` cluster. Two services answer requests: `checkout` fails 3% of its requests, and `catalogue` fails none. A `load` Pod calls both in a loop. `node-exporter`, one Pod per node, publishes each node's CPU, memory and network counters on port 9100. It uses `hostNetwork` so that it listens on the node's own address.

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act11.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
mkdir -p dashboard && cd dashboard
cat >| shopsvc.py <<'EOF'
import http.server, os, random, time

ERRORS = float(os.environ.get("ERRORS") or 0)    # share of requests that fail with a 500
EDGES = [0.025, 0.05, 0.1, 0.25, float("inf")]
codes = {"200": 0, "500": 0}
buckets, total = [0] * len(EDGES), 0.0

class Shop(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global total
        if self.path == "/metrics":
            out = ["# TYPE http_requests_total counter"]
            out += [f'http_requests_total{{code="{c}"}} {n}' for c, n in codes.items()]
            out.append("# TYPE http_request_duration_seconds histogram")
            for edge, n in zip(EDGES, buckets):
                le = "+Inf" if edge == float("inf") else edge
                out.append(f'http_request_duration_seconds_bucket{{le="{le}"}} {n}')
            out += [f"http_request_duration_seconds_sum {total}",
                    f"http_request_duration_seconds_count {sum(codes.values())}"]
            body = ("\n".join(out) + "\n").encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4")   # Prometheus 3 refuses a scrape without one
            self.end_headers(); self.wfile.write(body); return
        took = random.uniform(0.01, 0.06)          # a normal request: 10-60 ms
        time.sleep(took)
        code = "500" if random.random() < ERRORS else "200"
        codes[code] += 1; total += took
        for i, edge in enumerate(EDGES):
            if took <= edge: buckets[i] += 1
        self.send_response(int(code)); self.end_headers()
    def log_message(self, *a): pass

http.server.ThreadingHTTPServer(("0.0.0.0", 8080), Shop).serve_forever()
EOF
kubectl create configmap shopsvc --from-file=shopsvc.py
shop() {   # name, share of failing requests
  kubectl apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata: {name: $1, labels: {app: $1}}
spec:
  containers:
  - name: c
    image: python:3.12-slim
    command: ["python3", "/app/shopsvc.py"]
    env: [{name: ERRORS, value: "$2"}]
    volumeMounts: [{name: app, mountPath: /app}]
  volumes: [{name: app, configMap: {name: shopsvc}}]
---
apiVersion: v1
kind: Service
metadata: {name: $1}
spec:
  selector: {app: $1}
  ports: [{port: 8080}]
EOF
}
shop checkout 0.03
shop catalogue 0
kubectl run load --image=nicolaka/netshoot -- sh -c \
  'while true; do curl -s -o /dev/null checkout:8080; curl -s -o /dev/null catalogue:8080; done'
kubectl apply -f - <<'EOF'
apiVersion: apps/v1
kind: DaemonSet
metadata: {name: node-exporter}
spec:
  selector: {matchLabels: {app: node-exporter}}
  template:
    metadata: {labels: {app: node-exporter}}
    spec:
      hostNetwork: true                 # listen on the node's own address, port 9100
      tolerations: [{operator: Exists}] # run on the control-plane node too
      containers:
      - {name: c, image: prom/node-exporter:v1.8.2}
EOF
kubectl rollout status daemonset/node-exporter --timeout=180s
kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name} {.status.addresses[0].address}{"\n"}{end}'
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse, so the commands work a second time.) Lines that only say an object was `created` are left out of the outputs below.

```
daemonset.apps/node-exporter created
Waiting for daemon set "node-exporter" rollout to finish: 0 of 2 updated pods are available...
Waiting for daemon set "node-exporter" rollout to finish: 1 of 2 updated pods are available...
daemon set "node-exporter" successfully rolled out
netlab-control-plane 172.19.0.2
netlab-worker 172.19.0.3
```

`shopsvc.py` counts requests by response code, and their durations in a histogram, exactly as lesson 03 did by hand.

### RED and USE, by hand, before any dashboard

Prometheus scrapes both services, giving each a `service` label, and both nodes. Its rules file holds the service level objective (SLO) for this lesson: **99% of requests succeed**. A **recording rule** computes a query on a loop and stores the answer as a new series, so that a dashboard or an alert reads one ready-made number.

```bash
# [mac]
NODES=$(kubectl get nodes -o jsonpath='{range .items[*]}"{.status.addresses[0].address}:9100",{end}')
cat >| prometheus.yml <<EOF
global: {scrape_interval: 5s, evaluation_interval: 5s}   # rules run as often as scrapes
rule_files: [/etc/prom/slo.yml]
scrape_configs:
- job_name: shop
  static_configs:
  - {targets: ["checkout:8080"], labels: {service: checkout}}
  - {targets: ["catalogue:8080"], labels: {service: catalogue}}
- job_name: node
  static_configs: [{targets: [${NODES%,}]}]
EOF
cat >| slo.yml <<'EOF'
groups:
- name: slo
  rules:
  - record: service:error_ratio:rate5m            # share of requests failing, per service
    expr: |
      sum by (service) (rate(http_requests_total{code="500"}[5m]))
        / sum by (service) (rate(http_requests_total[5m]))
  - record: service:burn_rate:rate5m              # 1 = spending the budget exactly on time
    expr: service:error_ratio:rate5m / (1 - 0.99)  # the promise: 99% of requests succeed
EOF
cat prometheus.yml
kubectl create configmap prom --from-file=prometheus.yml --from-file=slo.yml
kubectl apply -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata: {name: prom, labels: {app: prom}}
spec:
  containers:
  - name: c
    image: prom/prometheus:v3.0.1
    args: ["--config.file=/etc/prom/prometheus.yml"]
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
kubectl wait --for=condition=Ready pod --all --timeout=180s
sleep 60
```

```
global: {scrape_interval: 5s, evaluation_interval: 5s}   # rules run as often as scrapes
rule_files: [/etc/prom/slo.yml]
scrape_configs:
- job_name: shop
  static_configs:
  - {targets: ["checkout:8080"], labels: {service: checkout}}
  - {targets: ["catalogue:8080"], labels: {service: catalogue}}
- job_name: node
  static_configs: [{targets: ["172.19.0.2:9100","172.19.0.3:9100"]}]
```

(`${NODES%,}` drops the trailing comma. `evaluation_interval` is how often rules run; it defaults to one minute, which is too slow for a lab.)

`service:burn_rate:rate5m` is lesson 05's burn rate made into a series. The budget is the 1% of requests the promise allows to fail. A burn rate of 1 spends it exactly on time, and 3 spends a month's budget in ten days. The naming follows a common convention: what the series is grouped by, what it measures, and how it was computed.

Wait a minute for data, then ask Prometheus for the RED row, one service per line. `q` runs one query and prints one number per series:

```bash
# [mac]
q() { kubectl exec load -- curl -s -G prom:9090/api/v1/query --data-urlencode "query=$1" \
  | python3 -c "import json,sys
for r in json.load(sys.stdin)['data']['result']:
    print(f\"{r['metric'].get('service', r['metric'].get('instance', '')):18} {float(r['value'][1]):.3f}\")"; }
echo "rate (requests/s)"; q 'sum by (service) (rate(http_requests_total[1m]))'
echo "errors (share failing)"; q 'service:error_ratio:rate5m'
echo "duration (p99, s)"; q 'histogram_quantile(0.99, sum by (service, le) (rate(http_request_duration_seconds_bucket[1m])))'
echo "burn rate"; q 'service:burn_rate:rate5m'
```

```
rate (requests/s)
catalogue          11.085
checkout           10.982
errors (share failing)
catalogue          0.000
checkout           0.030
duration (p99, s)
catalogue          0.097
checkout           0.098
burn rate
catalogue          0.000
checkout           3.013
```

Three numbers per service, and the answer at 3 a.m.: both services are being served at the same rate and speed, and `checkout` is failing 3% of requests, spending its budget three times too fast. (The p99 of 0.097 seconds is lesson 03's interpolation inside the 0.05–0.1 bucket. No request here takes more than 0.06 seconds.)

Now USE for the nodes:

```bash
# [mac]
echo "CPU utilisation"; q '1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[1m]))'
echo "CPU saturation (load per core)"; q 'node_load1 / on (instance) count by (instance) (node_cpu_seconds_total{mode="idle"})'
echo "network receive errors (per s)"; q 'sum by (instance) (rate(node_network_receive_errs_total[1m]))'
```

```
CPU utilisation
172.19.0.3:9100    0.036
172.19.0.2:9100    0.103
CPU saturation (load per core)
172.19.0.3:9100    0.050
172.19.0.2:9100    0.050
network receive errors (per s)
172.19.0.3:9100    0.000
172.19.0.2:9100    0.000
```

Utilisation is the share of time the CPUs were not idle. Saturation is the load average (processes running or waiting to run) divided by the number of cores, which the query counts from the per-core idle counters: above 1, work is queueing. Errors is network packets the node failed to receive. Nothing is running out.

One thing is odd: the load per core is identical on both nodes. Read the raw counters behind those numbers on both nodes:

```bash
# [mac]
for ip in 172.19.0.2 172.19.0.3; do   # the two node addresses printed above
  echo "$ip $(kubectl exec load -- curl -s $ip:9100/metrics | grep -E '^node_load1 |^node_cpu_seconds_total\{cpu="0",mode="idle"\}' | tr '\n' ' ')"
done
```

```
172.19.0.2 node_cpu_seconds_total{cpu="0",mode="idle"} 328798.45 node_load1 0.51 
172.19.0.3 node_cpu_seconds_total{cpu="0",mode="idle"} 328798.52 node_load1 0.51 
```

The same idle seconds and the same load, to the hundredth. The two "nodes" of a kind cluster are containers sharing one kernel (Act IV), and CPU counters come from that kernel. So on kind, node USE numbers describe the whole Docker virtual machine. So don't read anything into the two utilisation lines differing: the counters underneath are the same. On real nodes, each machine has its own kernel and its own numbers.

### One dashboard, a variable instead of copies

That's answer (c)'s problem: ten copies means ten edits. A **dashboard variable** is a dropdown whose current value is substituted into every query. Write `{service="$service"}` once, and the same panels serve every service. The dropdown's choices come from a query too: `label_values(http_requests_total, service)` lists every value the `service` label has.

Write the dashboard as a file, in a Git repository:

```bash
# [mac]
mkdir -p dashboards && cd dashboards && git init -q && git config user.email you@example.com && git config user.name you
cat >| shop.json <<'EOF'
{
  "uid": "shop", "title": "Shop: is it broken?", "schemaVersion": 39,
  "templating": {"list": [
    {"name": "service", "type": "query", "datasource": {"type": "prometheus", "uid": "prom"},
     "query": "label_values(http_requests_total, service)", "refresh": 1}
  ]},
  "panels": [
    {"id": 1, "type": "timeseries", "title": "Rate: requests per second", "gridPos": {"x": 0, "y": 0, "w": 8, "h": 6},
     "targets": [{"refId": "A", "expr": "sum(rate(http_requests_total{service=\"$service\"}[1m]))"}]},
    {"id": 2, "type": "timeseries", "title": "Errors: share failing", "gridPos": {"x": 8, "y": 0, "w": 8, "h": 6},
     "targets": [{"refId": "A", "expr": "service:error_ratio:rate5m{service=\"$service\"}"}]},
    {"id": 3, "type": "timeseries", "title": "Duration: p99 seconds", "gridPos": {"x": 16, "y": 0, "w": 8, "h": 6},
     "targets": [{"refId": "A", "expr": "histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket{service=\"$service\"}[1m])))"}]},
    {"id": 4, "type": "stat", "title": "Error budget burn (1 = on budget)", "gridPos": {"x": 0, "y": 6, "w": 8, "h": 6},
     "targets": [{"refId": "A", "expr": "service:burn_rate:rate5m{service=\"$service\"}"}]},
    {"id": 5, "type": "timeseries", "title": "Nodes: CPU utilisation", "gridPos": {"x": 8, "y": 6, "w": 8, "h": 6},
     "targets": [{"refId": "A", "expr": "1 - avg by (instance) (rate(node_cpu_seconds_total{mode=\"idle\"}[1m]))"}]},
    {"id": 6, "type": "timeseries", "title": "Nodes: CPU saturation (load per core)", "gridPos": {"x": 16, "y": 6, "w": 8, "h": 6},
     "targets": [{"refId": "A", "expr": "node_load1 / on (instance) count by (instance) (node_cpu_seconds_total{mode=\"idle\"})"}]}
  ]
}
EOF
git add shop.json && git commit -qm "shop dashboard: RED for one service, USE for nodes"
cd ..
```

The first row is RED for the chosen `$service`, plus its burn rate. The second row is USE for every node. Six panels, each answering one question. (`gridPos` places a panel on Grafana's grid, which is 24 columns wide, so `w: 8` is a third of the row. `refId` names a query inside its panel, `schemaVersion` is the version of Grafana's dashboard format, and `refresh: 1` reloads the variable's choices when the dashboard opens.)

### The file is the dashboard

Grafana reads dashboards from a folder (lesson 05b provisioned one the same way). Here the folder is a ConfigMap made from the file in Git. The chain has four links:

```
 shop.json in Git ──you run kubectl create configmap──► ConfigMap ──kubelet rewrites the mounted file──► Grafana re-reads every 10 s
```

`allowUiUpdates: false` tells Grafana not to accept changes from its own web page:

```bash
# [mac]
cat >| grafana.yaml <<'EOF'
apiVersion: v1
kind: ConfigMap
metadata: {name: grafana-provisioning}
data:
  datasource.yml: |
    apiVersion: 1
    datasources:
    - {name: Prometheus, type: prometheus, uid: prom, url: "http://prom:9090", access: proxy, isDefault: true}
  dashboards.yml: |
    apiVersion: 1
    providers:
    - name: git
      type: file
      allowUiUpdates: false             # the file is the only way to change it
      updateIntervalSeconds: 10         # re-read the folder every 10 s
      options: {path: /var/lib/grafana/dashboards}
---
apiVersion: v1
kind: Pod
metadata: {name: grafana, labels: {app: grafana}}
spec:
  containers:
  - name: c
    image: grafana/grafana:11.4.0
    env:
    - {name: GF_AUTH_ANONYMOUS_ENABLED, value: "true"}
    - {name: GF_AUTH_ANONYMOUS_ORG_ROLE, value: Admin}
    volumeMounts:
    - {name: prov, mountPath: /etc/grafana/provisioning/datasources/datasource.yml, subPath: datasource.yml}
    - {name: prov, mountPath: /etc/grafana/provisioning/dashboards/dashboards.yml, subPath: dashboards.yml}
    - {name: dashboards, mountPath: /var/lib/grafana/dashboards}
  volumes:
  - {name: prov, configMap: {name: grafana-provisioning}}
  - {name: dashboards, configMap: {name: dashboards}}
---
apiVersion: v1
kind: Service
metadata: {name: grafana}
spec:
  selector: {app: grafana}
  ports: [{port: 3000}]
EOF
kubectl create configmap dashboards --from-file=dashboards/shop.json
kubectl apply -f grafana.yaml
kubectl wait --for=condition=Ready pod/grafana --timeout=180s
sleep 15
show() { kubectl exec load -- curl -s grafana:3000/api/dashboards/uid/shop | python3 -c "import json,sys
d=json.load(sys.stdin)['dashboard']
print('version', d['version'], '| variable:', d['templating']['list'][0]['name'])
for p in d['panels']: print(' ', p['title'])"; }
show
kubectl exec load -- curl -s -G prom:9090/api/v1/label/service/values
echo
```

```
version 1 | variable: service
  Rate: requests per second
  Errors: share failing
  Duration: p99 seconds
  Error budget burn (1 = on budget)
  Nodes: CPU utilisation
  Nodes: CPU saturation (load per core)
{"status":"success","data":["catalogue","checkout"]}
```

The dashboard has its six panels and the `service` variable, and the variable's two choices are the label values Prometheus holds. To look at it yourself, run `kubectl port-forward pod/grafana 3000` and open `http://localhost:3000`.

Now answer (d). Try to save a change the way someone would at 3 a.m., through Grafana's API, which is what its Save button calls:

```bash
# [mac]
kubectl exec load -- curl -s -X POST -H 'Content-Type: application/json' grafana:3000/api/dashboards/db \
  -d '{"dashboard": {"uid": "shop", "title": "Shop: edited by hand"}, "overwrite": true}'
```

```
{"message":"Cannot save provisioned dashboard"}
```

Refused. A fix made in the web page would otherwise live only in Grafana's own database: unreviewed, unversioned, and lost when Grafana is rebuilt. With this setting, the only way to change the dashboard is the way you change code. That is **dashboard as code**: edit the file, commit it, and let it roll out:

```bash
# [mac]
cd dashboards
sed -i '' 's/"Errors: share failing"/"Errors: share of requests failing (5 min)"/' shop.json
git commit -qam "shop dashboard: say which window the error share uses"
git log --oneline
cd ..
kubectl create configmap dashboards --from-file=dashboards/shop.json --dry-run=client -o yaml | kubectl apply -f -
s=$SECONDS
until show | grep -q "5 min"; do sleep 5; done
echo "Grafana picked it up after $((SECONDS-s)) s"
show
```

```
f0060c7 shop dashboard: say which window the error share uses
6829057 shop dashboard: RED for one service, USE for nodes
Warning: resource configmaps/dashboards is missing the kubectl.kubernetes.io/last-applied-configuration annotation which is required by kubectl apply. kubectl apply should only be used on resources created declaratively by either kubectl create --save-config or kubectl apply. The missing annotation will be patched automatically.
Grafana picked it up after 67 s
version 2 | variable: service
  Rate: requests per second
  Errors: share of requests failing (5 min)
  Duration: p99 seconds
  Error budget burn (1 = on budget)
  Nodes: CPU utilisation
  Nodes: CPU saturation (load per core)
```

(`sed -i ''` is the macOS form; on Linux it is `sed -i`.) The change is a commit with a message, and it reached Grafana in about a minute. Most of that minute is the kubelet rewriting the mounted file, the same delay Act VII 05 timed at 64 seconds. One link in the chain is still you: anyone who can edit the ConfigMap directly can still change the dashboard without Git. To close that, keep the ConfigMap in the repository too (a kustomize `configMapGenerator`, Act VII 08, makes it from `shop.json`) and let Argo CD apply it (Act VII 08d). Then a merged pull request is the only way in.

### The cluster's way

Two tools do these jobs at scale:

- **Pyrra** generates recording rules like `slo.yml`, and alerts at several burn rates, from one short SLO object. That replaces typing PromQL for every service.
- **Grafana's dashboards-as-code tools**, such as the Grafonnet library or Grafana's operator, generate the JSON instead of hand-writing it.

Both produce what you just wrote by hand: rules, and JSON in Git.

### What this cannot show

- **Which request failed.** RED is counts. Following one request is lessons 06 and 06b.
- **A service nobody scrapes.** It's missing from the dropdown, not shown as broken (lesson 04).
- **A promise you didn't make.** A burn rate needs an SLO. Without the number 99%, "3% errors" is neither good nor bad.

### Tear it down

```bash
# [mac]
kubectl delete pod checkout catalogue load prom grafana
kubectl delete daemonset node-exporter --cascade=foreground   # wait until its Pods are gone too
kubectl delete service checkout catalogue prom grafana
kubectl delete configmap shopsvc prom dashboards grafana-provisioning
cd .. && rm -rf dashboard
kubectl get all
```

Only `service/kubernetes` should be left.

> **Check yourself**
>
> 1. Which three numbers does RED ask for, and which three does USE ask for? Which one fits a node?
> 2. `checkout` has a burn rate of 3. How long would a 30-day budget last?
> 3. Why does one dashboard with a `$service` variable beat ten copies?
> 4. Why did Grafana refuse the API save, and where must the change be made instead?
> 5. Why did both kind nodes report the same load?

> **You understand this when you can** lay out a dashboard that answers "is it broken, and where" in the first row; turn an SLO into recording rules and read a burn rate; replace copied dashboards with a variable; and keep a dashboard in Git so that the file is the only way to change it.

**New words:** RED · USE · dashboard variable · dashboard as code · SLO

**Not in this lesson:** running Pyrra; alerting on burn rate over two windows at once (Pyrra's default).

**Where you are now:** you can build the one dashboard someone opens first, kept in Git, with a burn rate that says how fast the promise is being broken.

**Which raises:** the burn rate jumped right after a deploy, and nobody looked for twenty minutes. **If a number can say a release is breaking the promise, why does a person have to be the one to roll it back?**

---

↑ **[Act XI overview](README.md)** · Prev: **[A panel is a query](05b-a-panel-is-a-query.md)** · Next: **[A deploy that rolls itself back](05d-a-deploy-that-rolls-itself-back.md)** →
