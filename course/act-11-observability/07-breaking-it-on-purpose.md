# Breaking it on purpose

Every alert in this act was tested against the failure it was written for. Lesson 05's rule fired when a target went down, because you took the target down.

Here is the situation. Last month checkout was so slow for forty minutes that customers gave up and left. The team had an error-rate alert, and it never fired. The post-mortem asked the obvious question: what else would it not fire for, or fire for too late? Nobody knew, because the only way the team had ever tested its alerts was by having an outage.

> **Predict first —** the frontend calls a backend by its name. Its only alert fires when more than 5% of its requests fail, for 30 seconds. For each fault, say whether the alert fires, and if so, how soon.
> **(a)** The frontend can't reach the DNS server.
> **(b)** The frontend can resolve the backend's name, but can't connect to it.
> **(c)** The backend still answers, but every reply is 300 ms late.

### The map: three of the five questions, one fault each

Act V 08 debugged a failing call with five questions, in the order a call happens: the name, the route, the rules, the connection, the program. A fault at each step looks different from the outside, so a test of your alerts should break one step at a time. This lesson breaks three:

| Act V's question | The fault this lesson injects | How it's done by hand |
|---|---|---|
| The name | DNS unreachable | a NetworkPolicy that blocks the frontend's DNS traffic (the trap Act V 07b warned about) |
| The rules | the backend unreachable | a NetworkPolicy that lets nothing reach the backend |
| The connection and the program | every reply late | `tc netem` adds delay on the backend's interface |

Breaking a working system on purpose, in a controlled way, to see whether the people and alerts watching it notice, is a **chaos experiment**. Act X 09d already injected a fault, inside the mesh. This is a different place to do it:

| | Act X 09d's fault injection | This lesson |
|---|---|---|
| Where the fault lives | the mesh proxy, per request | the Pod's network namespace, every packet |
| What it can break | calls through the mesh, chosen by header | any traffic, mesh or not |
| How it ends | when you edit the route | by hand, or on a timer (Chaos Mesh) |

Do each one by hand first, then with the tool.

### The bench

The same `netlab` cluster. `frontend.py` answers each request by calling `http://backend:8080/` with a 2-second timeout, and turns any failure into a `502`. It counts its own responses by code and duration, as lesson 05c's service did. `load` calls the frontend in a loop, one request after another; `curl -m 5` gives up on a request after 5 seconds and starts the next. Prometheus has one alert, the one the team had: more than 5% of requests failing, for 30 seconds.

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act11.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
mkdir -p chaos && cd chaos
cat >| frontend.py <<'EOF'
import http.server, urllib.request, time

EDGES = [0.1, 0.25, 0.5, 1.0, 2.5, float("inf")]
codes = {"200": 0, "502": 0}
buckets, total = [0] * len(EDGES), 0.0

class Frontend(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        global total
        if self.path == "/metrics":
            out = ["# TYPE http_requests_total counter"]
            out += [f'http_requests_total{{code="{c}"}} {n}' for c, n in codes.items()]
            out.append("# TYPE http_request_duration_seconds histogram")
            for edge, n in zip(EDGES, buckets):
                out.append(f'http_request_duration_seconds_bucket{{le="{"+Inf" if edge == float("inf") else edge}"}} {n}')
            out += [f"http_request_duration_seconds_sum {total}",
                    f"http_request_duration_seconds_count {sum(codes.values())}"]
            body = ("\n".join(out) + "\n").encode()
            self.send_response(200); self.send_header("Content-Type", "text/plain; version=0.0.4")
            self.end_headers(); self.wfile.write(body); return
        start = time.time()
        try:                                   # the frontend's whole job: ask the backend, by name
            urllib.request.urlopen("http://backend:8080/", timeout=2).read()
            code = "200"
        except Exception:
            code = "502"                       # any failure upstream becomes a 502 here
        took = time.time() - start
        codes[code] += 1; total += took
        for i, edge in enumerate(EDGES):
            if took <= edge: buckets[i] += 1
        self.send_response(int(code)); self.end_headers()
    def log_message(self, *a): pass

http.server.ThreadingHTTPServer(("0.0.0.0", 8080), Frontend).serve_forever()
EOF
cat >| backend.py <<'EOF'
import http.server

class Backend(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok\n")
    def log_message(self, *a): pass

http.server.ThreadingHTTPServer(("0.0.0.0", 8080), Backend).serve_forever()
EOF
kubectl create configmap shop --from-file=frontend.py --from-file=backend.py
for app in backend frontend; do
  kubectl apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata: {name: $app, labels: {app: $app}}
spec:
  containers:
  - name: c
    image: python:3.12-slim
    command: ["python3", "/app/$app.py"]
    volumeMounts: [{name: app, mountPath: /app}]
  volumes: [{name: app, configMap: {name: shop}}]
---
apiVersion: v1
kind: Service
metadata: {name: $app}
spec:
  selector: {app: $app}
  ports: [{port: 8080}]
EOF
done
kubectl run load --image=nicolaka/netshoot -- sh -c 'while true; do curl -s -o /dev/null -m 5 frontend:8080; done'
cat >| alerts.yml <<'EOF'
groups:
- name: shop
  rules:
  - alert: FrontendErrors                # the alert the team already had
    expr: sum(rate(http_requests_total{code="502"}[1m])) / sum(rate(http_requests_total[1m])) > 0.05
    for: 30s
EOF
cat >| prometheus.yml <<'EOF'
global: {scrape_interval: 5s, evaluation_interval: 5s}
rule_files: [/etc/prom/alerts.yml]
scrape_configs:
- job_name: frontend
  static_configs: [{targets: ["frontend:8080"]}]
EOF
prom() {   # (re)start Prometheus with the current two files
  kubectl delete pod prom --ignore-not-found --wait >/dev/null
  kubectl create configmap prom --from-file=prometheus.yml --from-file=alerts.yml --dry-run=client -o yaml | kubectl apply -f - >/dev/null
  kubectl apply -f - >/dev/null <<'EOF'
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
  kubectl wait --for=condition=Ready pod/prom --timeout=120s >/dev/null
}
prom
kubectl wait --for=condition=Ready pod --all --timeout=180s
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse, so the commands work a second time.) Lines that only say an object was `created` are left out of the outputs below. The outputs below came from a run in a namespace called `hops-verify`. Where yours says `default`, that's the only difference.

`look` prints the frontend's RED row (lesson 05c) and every alert with its state. It asks for three queries in one: `label_replace` gives each result a label `n` naming it, and `or` joins the three into one answer:

```bash
# [mac]
look() {   # the RED row for the frontend, then every alert and its state
  kubectl exec load -- curl -s -G prom:9090/api/v1/query --data-urlencode 'query=
      label_replace(sum(rate(http_requests_total[1m])), "n", "rate", "", "") or
      label_replace(sum(rate(http_requests_total{code="502"}[1m])) / sum(rate(http_requests_total[1m])), "n", "errors", "", "") or
      label_replace(histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket[1m]))), "n", "p99", "", "")' \
    | python3 -c "import json,sys; print('  '.join(f\"{r['metric']['n']}={float(r['value'][1]):.2f}\" for r in json.load(sys.stdin)['data']['result']))"
  kubectl exec load -- curl -s prom:9090/api/v1/alerts \
    | python3 -c "import json,sys; a=json.load(sys.stdin)['data']['alerts']; print('  alerts:', ', '.join(f\"{x['labels']['alertname']} {x['state']}\" for x in a) or 'none')"
}
sleep 45; look
```

```
rate=158.82  errors=0.00  p99=0.10
  alerts: none
```

Healthy: about 160 requests a second, no errors, a p99 of 0.1 seconds, no alerts.

### Fault 1: the name

Block the frontend's traffic to the DNS server. The policy allows the frontend to reach the backend's Pods and nothing else. Then time one lookup from inside the frontend:

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: break-dns}
spec:
  podSelector: {matchLabels: {app: frontend}}
  policyTypes: [Egress]
  egress:                                 # the frontend may reach the backend's Pods, and nothing else:
  - to: [{podSelector: {matchLabels: {app: backend}}}]   # not even the DNS server
    ports: [{port: 8080}]
EOF
sleep 5
kubectl exec frontend -- python3 -c "
import socket, time
t = time.time()
try:
    socket.getaddrinfo('backend', 8080)
except OSError as e:
    print(f'lookup failed after {time.time() - t:.0f} s: {e}')"
kubectl exec frontend -- cat /etc/resolv.conf
for i in 1 2 3 4 5 6; do sleep 30; echo "after $((25 + 30*i)) s:"; look; done
kubectl delete networkpolicy break-dns
sleep 75; look
```

```
networkpolicy.networking.k8s.io/break-dns created
lookup failed after 20 s: [Errno -3] Temporary failure in name resolution
search hops-verify.svc.cluster.local svc.cluster.local cluster.local
nameserver 10.96.0.10
options ndots:5
after 55 s:
rate=1.85  errors=0.06  p99=2.50
  alerts: none
after 85 s:
rate=0.20  errors=1.00  p99=2.50
  alerts: FrontendErrors pending
after 115 s:
rate=0.20  errors=1.00  p99=2.50
  alerts: FrontendErrors firing
after 145 s:
rate=0.20  errors=1.00  p99=2.50
  alerts: FrontendErrors firing
after 175 s:
rate=0.20  errors=1.00  p99=2.50
  alerts: FrontendErrors firing
after 205 s:
rate=0.20  errors=1.00  p99=2.50
  alerts: FrontendErrors firing
rate=214.21  errors=0.00  p99=0.10
  alerts: none
```

That's (a), and it's slower than you'd think. Read the timeline:

- **One lookup took 20 seconds to fail.** The search list has three entries before the bare name (Act V 05), and with DNS unreachable the resolver waits for each to time out: four names, about 5 seconds each.
- **So for the first 20 seconds of the outage, nothing failed.** Every request was still waiting for its lookup. A waiting request isn't counted until it finishes, so the error counter didn't move. What did move was the rate: down from about 160 a second to under 2. `load` gives up on each request after 5 seconds and starts the next, so it sends far fewer.
- **At 55 seconds, errors were only 6%.** The one-minute window still held the healthy traffic from before the fault.
- **At 85 seconds, errors reached 100%**, and the alert went `pending`. It fired 30 seconds later, at 115 seconds.

So the error alert *does* see a DNS outage, nearly two minutes late: the lookup timeout, plus the one-minute window filling with failures, plus its own `for: 30s`. The rate fell within the first minute. **The earliest signal of a DNS outage is traffic disappearing, not errors appearing.** An alert on a sudden drop in rate would have fired first.

Notice the p99 too: 2.50 seconds, while every request was taking 20. The histogram's largest bucket edge is 2.5 seconds (lesson 03), and `histogram_quantile` can't report anything beyond the last edge you gave it. Choose bucket edges that reach past your timeouts.

### Fault 2: the rules

Now a policy that lets nothing reach the backend:

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: break-path}
spec:
  podSelector: {matchLabels: {app: backend}}
  policyTypes: [Ingress]                  # no ingress rules: nothing may reach the backend
EOF
sleep 90; look
kubectl delete networkpolicy break-path
sleep 75; look
```

```
networkpolicy.networking.k8s.io/break-path created
rate=0.51  errors=1.00  p99=2.48
  alerts: FrontendErrors firing
rate=214.66  errors=0.00  p99=0.10
  alerts: none
```

That's (b). Every request now fails at the frontend's 2-second timeout: errors at 100%, a p99 of 2.48 seconds, and **`FrontendErrors` firing**. The alert works for this fault, because the frontend's own timeout turns a hang into an error within 2 seconds. That timeout covers connecting and reading, but not the name lookup, which is why the DNS fault took 20 seconds per request to become an error.

### Fault 3: the connection

Add 300 ms of delay to every packet the backend sends. `tc` (traffic control) with `netem` (network emulator) does it on the backend's `eth0`. `qdisc` (queueing discipline) is the rule that decides how an interface sends its packets, and `root` replaces the interface's default one. The backend's own image has no `tc`, so run it from a debug container (Act V 08b), which shares the Pod's network namespace. Changing an interface needs `NET_ADMIN`, so use the `netadmin` profile (Act V 08d). `--target=c` isn't needed for `tc`; it's there so the container could also see the backend's processes:

```bash
# [mac]
kubectl debug backend --image=nicolaka/netshoot --profile=netadmin --target=c --container=slow -- \
  tc qdisc add dev eth0 root netem delay 300ms
sleep 90; look
kubectl debug backend --image=nicolaka/netshoot --profile=netadmin --target=c --container=fast -- \
  tc qdisc del dev eth0 root
sleep 75; look
```

```
Targeting container "c". If you don't see processes from this container it may be because the container runtime doesn't support this feature.
rate=1.62  errors=0.00  p99=0.99
  alerts: none
Targeting container "c". If you don't see processes from this container it may be because the container runtime doesn't support this feature.
rate=216.29  errors=0.00  p99=0.10
  alerts: none
```

That's (c). The p99 went from 0.1 to 0.99 seconds, with no errors at all, so **no alert**. A slow shop isn't a broken shop to an error alert. (The p99 is near a second, not 300 ms, because both the connection handshake and the reply are delayed, and then lesson 03's interpolation inside the 0.5–1.0 bucket rounds it up.)

One fault was seen late, and one not at all. Add the alert the outage showed was missing, on the D of RED. 0.25 seconds is well above this shop's normal p99 of 0.1, and well below the 0.99 a slow backend causes. `prom` deletes and recreates the Prometheus Pod, so the new rule loads now instead of after the kubelet next refreshes the ConfigMap (about a minute, lesson 05c):

```bash
# [mac]
cat >> alerts.yml <<'EOF'
  - alert: FrontendSlow                  # the alert the outage showed was missing
    expr: histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket[1m]))) > 0.25
    for: 30s
EOF
prom
```

### The cluster's way: Chaos Mesh

The by-hand faults worked, but they share three problems: you had to remember to undo each one, each was typed differently, and nothing recorded what was done. **Chaos Mesh** turns each fault into an object: what to break, which Pods, for how long. Its `chaos-daemon` runs on each node that accepts ordinary Pods (here, the worker; the control-plane node's taint keeps it off, Act V 01b) and applies the fault inside the selected Pods' network namespaces, which is the same thing your debug container did. The chart is also published at `charts.chaos-mesh.org`; here it comes from the project's release on GitHub, which the course's other installs already use:

```bash
# [mac]
curl -sL https://github.com/chaos-mesh/chaos-mesh/archive/refs/tags/v2.7.2.tar.gz | tar xz chaos-mesh-2.7.2/helm
helm install chaos-mesh chaos-mesh-2.7.2/helm/chaos-mesh -n chaos-mesh --create-namespace \
  --set chaosDaemon.runtime=containerd --set chaosDaemon.socketPath=/run/containerd/containerd.sock \
  --set dashboard.create=false --wait >/dev/null
kubectl -n chaos-mesh get pods
```

```
NAME                                        READY   STATUS    RESTARTS   AGE
chaos-controller-manager-5bf785b798-5mlg4   1/1     Running   0          1s
chaos-controller-manager-5bf785b798-mh28v   1/1     Running   0          1s
chaos-controller-manager-5bf785b798-q8skr   1/1     Running   0          1s
chaos-daemon-sc75z                          1/1     Running   0          1s
chaos-dns-server-66c5b9cdcf-2htcm           1/1     Running   0          1s
```

The `runtime` and `socketPath` settings tell `chaos-daemon` that kind's nodes run containerd, and where its socket is. `chaos-dns-server` is for Chaos Mesh's DNS faults, which this lesson doesn't use. Now fault 3 again, as an object that undoes itself after two minutes:

```bash
# [mac]
NS=default   # the only namespace this experiment may touch
kubectl apply -f - <<EOF
apiVersion: chaos-mesh.org/v1alpha1
kind: NetworkChaos
metadata: {name: backend-slow}
spec:
  action: delay
  mode: all                               # every Pod the selector matches
  selector: {namespaces: [$NS], labelSelectors: {app: backend}}
  delay: {latency: 300ms}
  duration: 120s                          # then Chaos Mesh takes the delay away by itself
EOF
sleep 90; look
kubectl get networkchaos backend-slow -o jsonpath='{range .status.conditions[*]}{.type}={.status} {end}{"\n"}'
sleep 75; look
kubectl get networkchaos backend-slow -o jsonpath='{range .status.conditions[*]}{.type}={.status} {end}{"\n"}'
```

```
networkchaos.chaos-mesh.org/backend-slow created
rate=1.62  errors=0.00  p99=1.00
  alerts: FrontendSlow firing
Selected=True AllInjected=True AllRecovered=False Paused=False 
rate=162.69  errors=0.00  p99=0.10
  alerts: none
AllInjected=False AllRecovered=True Paused=False Selected=True 
```

The same p99 of about a second as by hand, and this time **`FrontendSlow` firing**. The conditions show the fault being applied (`AllInjected=True`), then gone after its `duration` with nobody typing anything (`AllRecovered=True`), and the shop back to normal. Because it is an object, the experiment can be reviewed, kept in Git and rerun every week. The same API has faults for DNS (`DNSChaos`), for cutting a network path (`NetworkChaos` with `action: partition`), and for killing Pods.

### What the experiments found

| Fault | What RED showed | The old alert | Fix |
|---|---|---|---|
| DNS unreachable | rate fell at once; errors came 85 s later | fired, after about 2 minutes | alert on a drop in rate; bucket edges past the timeout |
| backend unreachable | errors 100%, p99 at the timeout | fired | none needed |
| replies 300 ms late | p99 near a second, no errors | silent | a latency alert, added above |

### What this cannot test

- **Faults you didn't think of.** Each experiment tests one failure you named. The five questions are a list to start from, not a proof.
- **Production traffic.** One sequential client is not thousands of users. The shapes match, the sizes don't.
- **Your people.** An alert firing doesn't mean someone read it, understood it and acted. That's a test run with the team, not with Chaos Mesh.

### Tear it down

```bash
# [mac]
kubectl delete networkchaos backend-slow
helm uninstall chaos-mesh -n chaos-mesh >/dev/null
kubectl delete namespace chaos-mesh
kubectl get crd -o name | grep chaos-mesh.org | xargs kubectl delete >/dev/null
kubectl delete pod frontend backend load prom
kubectl delete service frontend backend prom
kubectl delete configmap shop prom
cd .. && rm -rf chaos
```

Only `service/kubernetes` should be left.

> **Check yourself**
>
> 1. Why did blocking DNS leave the error share near zero for the first minute, and what moved first?
> 2. Why did cutting off the backend show 100% errors faster than blocking DNS did?
> 3. A 300 ms delay set off no error alert. Which RED number showed it, and which alert would catch it?
> 4. What three things does a Chaos Mesh object add to a fault injected by hand?
> 5. Your team's only alert is on errors. Name a fault from this lesson it would miss, one it would catch late, and the alert you'd add for each.

> **You understand this when you can** inject a fault at the name, the rules and the connection, by hand and as a Chaos Mesh object; predict from RED which of them an error alert will see; and say why a request that hangs doesn't show up as an error until it finishes.

**New words:** chaos experiment

**Not in this lesson:** Chaos Mesh's DNS faults, which replace the cluster's DNS answers for selected Pods through `chaos-dns-server`; running experiments on a schedule; game days with the team.

**Where you are now:** you can test whether your alerts would see a fault before the fault happens, and you have seen an alert on errors alone catch one fault late and miss another entirely.

**Which raises:** every fault in this act was seen from outside the process, in counts, traces and packets. **What is the kernel doing underneath all of it, and can you watch that without slowing the program down?** That is Act XII.

---

↑ **[Act XI overview](README.md)** · Prev: **[Where the plain text lives in a mesh](06e-where-the-plain-text-lives.md)** · Next: **[What you can see, and from where](levels.md)** →
