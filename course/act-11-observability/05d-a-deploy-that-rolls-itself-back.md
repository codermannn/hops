# A deploy that rolls itself back

Lesson 05c gave the shop a burn rate: one number that says how fast a release is breaking the promise. A number like that is only useful if someone acts on it.

Here is the situation. On Friday afternoon a new version of `shop` goes out. Its error share doubles. The dashboard shows it, the burn rate shows it, and nobody looks for twenty minutes. When someone finally does, the fix is one command, `kubectl rollout undo`, which nobody had run. The information was there the whole time. What was missing was something that reads it and acts.

> **Predict first —** commit to an answer for each.
> **(a)** A Deployment's rolling update replaces Pods one by one. What does it check before moving on to the next Pod, and would it notice a version that fails 30% of its requests?
> **(b)** You want only one Pod in five to run the new version at first, with no service mesh. What decides that share?
> **(c)** An automatic rollback happens. Git still says the new version. Who is right, and what has to happen next?

### The map: who decides that a release is good

| What moves the release on | What it checks | Notices "30% of requests fail"? |
|---|---|---|
| A Deployment's rolling update | each new Pod is Ready (its readiness probe passes) | no: a Pod that answers 500s is still Ready |
| A person watching the dashboard | whatever they look at, when they look | only if they look |
| A loop that queries Prometheus | the new version's error share against a limit | yes, every few seconds |

That answers (a). A Deployment only knows whether Pods are up. Whether they're *right* is a number in Prometheus, and nothing in a Deployment reads Prometheus. So build the third row by hand first.

### The bench

The same `netlab` cluster and lesson 05c's `shopsvc.py`, which counts requests by response code. Prometheus finds the `shop` Pods itself this time, because the Pods of a release come and go and have no fixed names. `kubernetes_sd_configs` makes it watch the API server for Pods, so it needs a ServiceAccount and a Role that can list them (Act IX 06). Then `relabel_configs` decides what to do with each Pod it finds. Don't mix it up with lesson 04b's look-alike:

| Setting | Runs on | Its job here |
|---|---|---|
| `relabel_configs` | each discovered target, before any scrape | pick the Pods, and set their address and labels |
| `metric_relabel_configs` (04b) | each scraped sample, after the scrape | drop or rename series |

Each rule reads the Pod's facts, which arrive as labels starting `__meta_kubernetes_pod_`. The first keeps only Pods labelled `app: shop`. The second sets the address to scrape: the Pod's IP, with `:8080` added (`$1` is the value it read). The last two copy the Pod's `version` label and its `rollouts-pod-template-hash` label onto every series; Prometheus turns the dashes into underscores. You will need the hash later. A `load` Pod calls the `shop` Service in a loop.

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act11.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
mkdir -p rollback && cd rollback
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
cat >| prom.yaml <<'EOF'
apiVersion: v1
kind: ServiceAccount
metadata: {name: prom}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata: {name: prom}
rules: [{apiGroups: [""], resources: [pods], verbs: [get, list, watch]}]   # find Pods to scrape
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata: {name: prom}
roleRef: {apiGroup: rbac.authorization.k8s.io, kind: Role, name: prom}
subjects: [{kind: ServiceAccount, name: prom}]
---
apiVersion: v1
kind: ConfigMap
metadata: {name: prom}
data:
  prometheus.yml: |
    global: {scrape_interval: 5s}
    scrape_configs:
    - job_name: shop
      kubernetes_sd_configs: [{role: pod, namespaces: {own_namespace: true}}]   # every Pod, found by watching the API
      relabel_configs:
      - {source_labels: [__meta_kubernetes_pod_label_app], regex: shop, action: keep}
      - {source_labels: [__meta_kubernetes_pod_ip], target_label: __address__, replacement: "$1:8080"}
      - {source_labels: [__meta_kubernetes_pod_label_version], target_label: version}
      - {source_labels: [__meta_kubernetes_pod_label_rollouts_pod_template_hash], target_label: rollouts_pod_template_hash}
---
apiVersion: v1
kind: Pod
metadata: {name: prom, labels: {app: prom}}
spec:
  serviceAccountName: prom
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
---
apiVersion: v1
kind: Service
metadata: {name: shop}
spec:
  selector: {app: shop}
  ports: [{port: 8080}]
EOF
kubectl apply -f prom.yaml
kubectl run load --image=nicolaka/netshoot -- sh -c 'while true; do curl -s -o /dev/null shop:8080; done'
kubectl wait --for=condition=Ready pod/prom pod/load --timeout=180s
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse, so the commands work a second time.) Lines that only say an object was `created` are left out of the outputs below.

### By hand: a rollback is a loop

Run two versions side by side. Act X 09d split traffic by weight in a mesh; there's no mesh here: four Pods of `v1`, which fails nothing, and one Pod of `v2`, which fails 30%. The `shop` Service selects `app: shop`, so it spreads calls over all five Pods, and `v2` gets about one call in five. That answers (b): without a mesh, the share is the share of Pods. The `sleep 30` gives Prometheus time to find the new Pods and scrape them a few times.

```bash
# [mac]
version() {   # app, version, replicas, share of failing requests
  kubectl apply -f - <<EOF
apiVersion: apps/v1
kind: Deployment
metadata: {name: $1-$2}
spec:
  replicas: $3
  selector: {matchLabels: {app: shop, version: $2}}
  template:
    metadata: {labels: {app: shop, version: $2}}
    spec:
      containers:
      - name: c
        image: python:3.12-slim
        command: ["python3", "/app/shopsvc.py"]
        env: [{name: ERRORS, value: "$4"}]
        volumeMounts: [{name: app, mountPath: /app}]
      volumes: [{name: app, configMap: {name: shopsvc}}]
EOF
}
version shop v1 4 0
version shop v2 1 0.3
kubectl rollout status deployment/shop-v1 deployment/shop-v2 --timeout=180s
sleep 30
```

```
deployment.apps/shop-v1 created
deployment.apps/shop-v2 created
Waiting for deployment "shop-v1" rollout to finish: 0 of 4 updated replicas are available...
Waiting for deployment "shop-v1" rollout to finish: 1 of 4 updated replicas are available...
Waiting for deployment "shop-v1" rollout to finish: 2 of 4 updated replicas are available...
Waiting for deployment "shop-v1" rollout to finish: 3 of 4 updated replicas are available...
deployment "shop-v1" successfully rolled out
Waiting for deployment "shop-v2" rollout to finish: 0 of 1 updated replicas are available...
deployment "shop-v2" successfully rolled out
```

Now the controller. It is a loop: query the new version's error share, compare it with the limit, and if it's over, take the new version away. Here, with two Deployments, that means scaling `v2` to zero, the equivalent of Friday's `kubectl rollout undo`:

```bash
# [mac]
q() { kubectl exec load -- curl -s -G prom:9090/api/v1/query --data-urlencode "query=$1" \
  | python3 -c "import json,sys; r=json.load(sys.stdin)['data']['result']; print(f\"{float(r[0]['value'][1]):.3f}\" if r else 'no data')"; }
for i in 1 2 3 4 5 6; do
  share=$(q 'sum(rate(http_requests_total{code="500",version="v2"}[1m])) / sum(rate(http_requests_total{version="v2"}[1m]))')
  echo "check $i: v2 fails $share of its requests"
  if python3 -c "import sys; sys.exit(0 if '$share' != 'no data' and float('$share') > 0.05 else 1)"; then
    kubectl scale deployment shop-v2 --replicas=0
    echo "rolled back: v2 is above the 5% limit"; break
  fi
  sleep 10
done
kubectl delete deployment shop-v1 shop-v2
```

```
check 1: v2 fails 0.376 of its requests
deployment.apps/shop-v2 scaled
rolled back: v2 is above the 5% limit
```

That is the whole idea of an automatic rollback: **a loop that reads a number and runs one command.** It is lesson 05's alert loop with a hand on the controls, and the same reconciliation idea as every controller in Act VI. It is also missing everything you'd want in production. It doesn't survive your laptop closing. It doesn't record what it decided. And it doesn't stage the rollout. So hand the job to a controller that runs in the cluster.

### The cluster's way: Argo Rollouts

**Argo Rollouts** is a controller that replaces the Deployment with a `Rollout`: the same Pod template, plus a list of steps. Install it:

```bash
# [mac]
kubectl create namespace argo-rollouts
kubectl apply -n argo-rollouts -f https://github.com/argoproj/argo-rollouts/releases/download/v1.8.3/install.yaml >/dev/null
kubectl -n argo-rollouts rollout status deployment/argo-rollouts --timeout=180s
```

```
Waiting for deployment "argo-rollouts" rollout to finish: 0 of 1 updated replicas are available...
deployment "argo-rollouts" successfully rolled out
```

Two objects, in a Git repository. An `AnalysisTemplate` holds your loop's query, limit and timing. A `Rollout` runs `shop`, and its steps say: put one Pod in five on the new version, run the analysis, then go to all five. Who writes the hash? The Argo Rollouts controller. It makes a ReplicaSet for each version of the template, and labels that ReplicaSet's Pods with `rollouts-pod-template-hash`, a hash of the template. `podTemplateHashValue: Latest` passes the newest one to the template as `args.hash`, and `{{args.hash}}` in the query is replaced by it. The query uses the hash rather than `version` because the controller always sets the hash, while `version` is a label you might forget to change. `result[0]` is the first value the query returns. Each check the controller makes is recorded in an **analysis run**, an object you can read afterwards.

```bash
# [mac]
NS=default   # the namespace you're working in; the controller runs elsewhere, so it needs prom's full name
mkdir -p shop-deploy && cd shop-deploy && git init -q && git config user.email you@example.com && git config user.name you
cat >| rollout.yaml <<EOF
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata: {name: error-share}
spec:
  args: [{name: hash}]                  # which ReplicaSet's Pods to judge
  metrics:
  - name: error-share
    initialDelay: 30s                   # give the new Pods time to serve and be scraped
    interval: 10s
    count: 3                            # three measurements, ten seconds apart
    failureLimit: 0                     # one bad measurement fails the run
    successCondition: result[0] < 0.05  # the promise: under 5% failing
    provider:
      prometheus:
        address: http://prom.$NS.svc:9090
        query: |
          sum(rate(http_requests_total{code="500",rollouts_pod_template_hash="{{args.hash}}"}[1m]))
            / sum(rate(http_requests_total{rollouts_pod_template_hash="{{args.hash}}"}[1m]))
---
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata: {name: shop}
spec:
  replicas: 5
  selector: {matchLabels: {app: shop}}
  template:
    metadata: {labels: {app: shop, version: v1}}
    spec:
      containers:
      - name: c
        image: python:3.12-slim
        command: ["python3", "/app/shopsvc.py"]
        env: [{name: ERRORS, value: "0"}]
        volumeMounts: [{name: app, mountPath: /app}]
      volumes: [{name: app, configMap: {name: shopsvc}}]
  strategy:
    canary:
      steps:
      - setWeight: 20                   # one Pod in five runs the new version
      - analysis:
          templates: [{templateName: error-share}]
          args: [{name: hash, valueFrom: {podTemplateHashValue: Latest}}]
      - setWeight: 100
EOF
git add . && git commit -qm "shop v1"
kubectl apply -f rollout.yaml
until [ "$(kubectl get rollout shop -o jsonpath='{.status.phase}')" = Healthy ]; do sleep 2; done
kubectl get rollout shop
```

```
analysistemplate.argoproj.io/error-share created
rollout.argoproj.io/shop created
NAME   DESIRED   CURRENT   UP-TO-DATE   AVAILABLE   AGE
shop   5         5         5            5           2s
```

That's `v1`, five Pods, healthy. Now the Friday release. Change the version label and the failure share in the file, commit it, apply it:

```bash
# [mac]
sed -i '' -e 's/version: v1}/version: v2}/' -e 's/value: "0"}/value: "0.3"}/' rollout.yaml
git commit -qam "shop v2"
git log --oneline
kubectl apply -f rollout.yaml
```

```
f6d2235 shop v2
afef8a6 shop v1
analysistemplate.argoproj.io/error-share unchanged
rollout.argoproj.io/shop configured
```

(`sed -i ''` is the macOS form; on Linux it is `sed -i`.) Watch it every ten seconds. `watch_rollout` prints the Rollout's phase, the latest analysis run, and how many running Pods each version has:

```bash
# [mac]
watch_rollout() {
  s=$SECONDS
  while true; do
    phase=$(kubectl get rollout shop -o jsonpath='{.status.phase}')
    pods=$(kubectl get pods -l app=shop -L version --no-headers | grep -v Terminating | awk '{print $NF}' | sort | uniq -c | tr -s ' ' | tr '\n' ',')
    run=$(kubectl get analysisrun -o jsonpath='{.items[-1:].status.phase}' 2>/dev/null || true)
    echo "$((SECONDS-s))s  phase=$phase  analysis=${run:--}  pods:${pods%,}"
    [ "$phase" = Degraded ] || [ "$phase" = Healthy -a $((SECONDS-s)) -gt 20 ] && break
    sleep 10
  done
}
watch_rollout
```

```
0s  phase=Progressing  analysis=-  pods: 4 v1, 1 v2
10s  phase=Progressing  analysis=Running  pods: 4 v1, 1 v2
21s  phase=Progressing  analysis=Running  pods: 4 v1, 1 v2
31s  phase=Degraded  analysis=Failed  pods: 5 v1
```

Read it as a story:

- **At 0 s**, the Rollout replaced one `v1` Pod with one `v2` Pod. One in five, as the first step said.
- **At 10 s and 21 s**, the analysis is waiting out its `initialDelay`, so that `v2` has served real requests and been scraped.
- **At 31 s**, the first measurement failed, the Rollout aborted, and the `v2` Pod was gone. All five Pods were `v1` again.

Nobody typed anything. Ask the analysis what it measured, and the Rollout why it stopped:

```bash
# [mac]
kubectl get analysisrun -o jsonpath='{range .items[-1:].status.metricResults[0].measurements[*]}{.phase} {.value}{"\n"}{end}'
kubectl get rollout shop -o jsonpath='{.status.message}{"\n"}'
```

```
Failed [0.274939200347294]
RolloutAborted: Rollout aborted update to revision 2: Metric "error-share" assessed Failed due to failed (1) > failureLimit (0)
```

One measurement: 27% of the new version's requests failed, against a limit of 5%. (`v2` fails 30% on average. Over a minute of one Pod's traffic, the share comes out a few points either side, which is why the hand loop read 0.376.) `failureLimit: 0` allows no failed measurement, so the run failed and the Rollout aborted. That analysis run is the record your loop never kept. The **automated rollback** is what the abort did: the stable `v1` ReplicaSet was scaled back up, and the canary down.

### Git and the cluster disagree

Now (c). The Rollout's phase is `Degraded`, and its spec still says `v2`, because that's what you applied and what Git says. The controller refused to finish the release, but it didn't change your file. If Argo CD (Act VII 08d) were applying this repository, it would show the app as `Synced`, because the cluster holds what Git says, and `Degraded`, because the release failed: Act VII 08d's two columns, disagreeing. **The cluster is right about the release, and Git is right about what was asked for.** Make them agree by undoing the commit:

```bash
# [mac]
git revert --no-edit HEAD >/dev/null
git log --oneline
kubectl apply -f rollout.yaml
until [ "$(kubectl get rollout shop -o jsonpath='{.status.phase}')" = Healthy ]; do sleep 2; done
kubectl get rollout shop
kubectl get pods -l app=shop -L version --no-headers | grep -v Terminating | awk '{print $NF}' | sort | uniq -c
```

```
ad98abb Revert "shop v2"
f6d2235 shop v2
afef8a6 shop v1
analysistemplate.argoproj.io/error-share unchanged
rollout.argoproj.io/shop configured
NAME   DESIRED   CURRENT   UP-TO-DATE   AVAILABLE   AGE
shop   5         5         5            5           34s
   5 v1
```

Healthy at once, with no canary step this time: the reverted template matches the stable ReplicaSet exactly, so there's nothing new to test. The history in Git now says what happened: `v1`, an attempted `v2`, and its revert.

This whole pattern, releasing to a small share first and letting a measurement decide whether to go on, is called **progressive delivery**.

### What this cannot catch

- **A failure your query doesn't measure.** The analysis judged the error share. A release that returns wrong answers with a `200` passes.
- **A failure that needs more traffic.** One Pod in five, for half a minute, at this lab's rate. A bug that appears once in ten thousand requests won't show up in thirty requests.
- **Users in the first share.** One request in five went to `v2` until the abort. A mesh (Act X 09d) can send one in a hundred instead, which lowers how many users the test reaches.

### Tear it down

```bash
# [mac]
cd ..
kubectl delete rollout shop
kubectl delete analysistemplate error-share
kubectl delete -n argo-rollouts -f https://github.com/argoproj/argo-rollouts/releases/download/v1.8.3/install.yaml >/dev/null
kubectl delete namespace argo-rollouts
kubectl delete pod prom load
kubectl delete service prom shop
kubectl delete configmap shopsvc prom
kubectl delete serviceaccount prom; kubectl delete role prom; kubectl delete rolebinding prom
cd .. && rm -rf rollback
```

Only `service/kubernetes` should be left.

> **Check yourself**
>
> 1. Why didn't a Deployment's rolling update notice that `v2` failed 30% of requests?
> 2. Without a mesh, what decided that `v2` got about one call in five?
> 3. Which three things does Argo Rollouts add to your hand-written loop?
> 4. How did the analysis query pick out only the new version's Pods?
> 5. After the abort, why did the Rollout stay `Degraded`, and what made it `Healthy`?

> **You understand this when you can** write a rollback as a loop that reads a number and runs one command; replace it with a Rollout and an AnalysisTemplate that abort a bad release without a person; read what the analysis measured; and bring Git back into line with the cluster after an automatic rollback.

**New words:** progressive delivery · analysis run · automated rollback

**Not in this lesson:** traffic routing through a mesh or Gateway (Argo Rollouts can set exact weights there instead of Pod counts); blue-green releases; analysis that compares the new version with the old one.

**Where you are now:** a release can now be judged by the same number your dashboard shows, and taken back by a controller that records why.

**Which raises:** the analysis judged the new version as a whole, by counting. When checkout is slow, a request passes through several services, and a count threw away which one it was. **Which of them was slow, for this one request?**

---

↑ **[Act XI overview](README.md)** · Prev: **[A dashboard someone can read at 3 a.m.](05c-a-dashboard-for-3am.md)** · Next: **[Which request was slow](06-which-request-was-slow.md)** →
