# When the sidecar bites

After the mesh went in, two things went wrong that nobody had changed any code for. The nightly batch Job never finishes. And a service that calls its dependency on its very first line logs a connection error at startup, then works.

Lesson 09b ended on the cause. A proxy runs *beside* the app, so the app and its proxy have to start in the right order, and stop in the right order. This lesson reproduces both failures, fixes both, shows a port name that silently turns features off, and then puts a number on what the second program costs.

> **Predict first —** commit to an answer for each.
> **(a)** A Job's Pod has an app container that finishes in a second and a proxy container that runs forever. Does the Job complete?
> **(b)** An app calls a service in its first second of life, and its proxy takes a few seconds to be ready. Does the first call work?
> **(c)** A Service has one port. Does it matter whether you name that port `http` or `tcp-web`?
> **(d)** What does the second program in every Pod cost, in latency and in memory?

### The bench

This lesson is self-contained. It repeats 09b's install (read 09b for what each piece is). You need a **kind** cluster you administer, running Kubernetes 1.29 or later, with no leftover `restricted` namespaces or default-deny policy in the namespaces below, plus `helm` and `curl`. The tarball URL is for an Apple-silicon Mac; pick yours from the [release page](https://github.com/istio/istio/releases/tag/1.31.2).

```bash
# [mac]
curl -sL https://github.com/istio/istio/releases/download/1.31.2/istio-1.31.2-osx-arm64.tar.gz | tar xz
kubectl create namespace istio-system
helm install istio-base istio-1.31.2/manifests/charts/base -n istio-system --wait
helm install istiod istio-1.31.2/manifests/charts/istio-control/istio-discovery -n istio-system \
  --set pilot.resources.requests.memory=256Mi --wait
kubectl create namespace shop
kubectl label namespace shop istio-injection=enabled
kubectl create deployment web -n shop --image=nginx:1.27-alpine --port=80
kubectl apply -n shop -f - <<'EOF'
apiVersion: v1
kind: Service
metadata: {name: web}
spec:
  selector: {app: web}
  ports: [{port: 80, name: http}]
EOF
kubectl run client -n shop --image=nicolaka/netshoot -- sleep 86400
kubectl rollout status deploy/web -n shop
kubectl wait -n shop --for=condition=Ready pod/client --timeout=120s
```

The Service port is named `http`, which matters in the third section. Save two test workloads to a file, so you can use them twice: a batch Job that makes one call and exits, and an app that calls out immediately.

```bash
# [mac]
cat > sidecar-tests.yaml <<'EOF'
apiVersion: batch/v1
kind: Job
metadata: {name: nightly}
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      containers:
      - name: batch
        image: nicolaka/netshoot
        command: ["sh","-c","curl -s -o /dev/null -w 'batch call: %{http_code}\\n' -m 5 http://web.shop"]
---
apiVersion: v1
kind: Pod
metadata: {name: eager}
spec:
  restartPolicy: Never
  containers:
  - name: eager
    image: nicolaka/netshoot
    command: ["sh","-c","curl -s -o /dev/null -w 'first call: %{http_code}\\n' -m 5 http://web.shop; echo exit=$?"]
EOF
kubectl apply -n shop -f sidecar-tests.yaml
sleep 20
kubectl get job nightly -n shop
kubectl get pods -n shop -l job-name=nightly
kubectl logs eager -n shop -c eager
kubectl get pod eager -n shop -o jsonpath='init={.spec.initContainers[*].name} containers={.spec.containers[*].name}{"\n"}'
```

```
NAME      STATUS     COMPLETIONS   DURATION   AGE
nightly   Complete   1/1           7s         15s
NAME            READY   STATUS      RESTARTS   AGE
nightly-9w8zs   0/2     Completed   0          15s
first call: 200
exit=0
init=istio-init istio-proxy containers=eager
```

On a current cluster **neither fails**, which is the opposite of what the opening promised. The difference is where the proxy was put. It is a **native sidecar**: an init container with `restartPolicy: Always`, as 09b showed, which sits in `init=` and not in `containers=`. The kubelet runs init containers in order, so `istio-init` finishes, `istio-proxy` starts, and only then does `eager` start. When the ordinary containers finish, the kubelet stops the sidecar and the Pod completes (`0/2 Completed`). Here is the order of events for each layout:

```
  native sidecar:  istio-init ─▶ istio-proxy starts ─▶ app starts ─▶ app exits ─▶ proxy stopped ─▶ Pod done
  classic:         istio-init ─▶ app and proxy start together ─▶ app calls out ✗ ─▶ app exits ─▶ proxy runs on
```

### The same mesh, the old way

Before Kubernetes 1.29 the proxy was an ordinary second container in `containers`, and Istio can still be told to do that. Switch `istiod` to it to see what the problem looked like for years:

```bash
# [mac]
helm upgrade istiod istio-1.31.2/manifests/charts/istio-control/istio-discovery -n istio-system \
  --set pilot.resources.requests.memory=256Mi --set pilot.env.ENABLE_NATIVE_SIDECARS=false --wait
kubectl delete job nightly -n shop --now; kubectl delete pod eager -n shop --now
sleep 25   # istiod's webhook needs a moment after the restart
kubectl apply -n shop -f sidecar-tests.yaml
sleep 70
kubectl get job nightly -n shop
kubectl get pods -n shop -l job-name=nightly
kubectl get pods -n shop -l job-name=nightly -o jsonpath='{range .items[0].status.containerStatuses[*]}{.name}: {.state.terminated.reason}{.state.running.startedAt}{"\n"}{end}'
kubectl logs job/nightly -n shop -c batch
kubectl logs eager -n shop -c eager
kubectl get pod eager -n shop -o jsonpath='init={.spec.initContainers[*].name} containers={.spec.containers[*].name}{"\n"}'
```

```
NAME      STATUS    COMPLETIONS   DURATION   AGE
nightly   Running   0/1           70s        70s
NAME            READY   STATUS   RESTARTS   AGE
nightly-lb2qs   1/2     Error    0          70s
batch: Error
istio-proxy: 2026-11-05T04:58:41Z
batch call: 000
first call: 000
exit=7
init=istio-init containers=eager istio-proxy
```

Both failures, reproduced, and the proxy is now in `containers` beside the app.

- **The first call fails** (`000`; curl exits 7, "could not connect"). `istio-init` has already finished, so the `REDIRECT` rule from 09b is in place and sends the call to port 15001, but the proxy that should listen there is still starting.
- **The Job never completes.** `batch` has exited (with `Error`, because its own first call failed the same way), yet the Job still says `Running 0/1` and the Pod `1/2`, because `istio-proxy` is still running and the Pod only finishes when every container has. Nothing here sets a deadline, so nothing ends it. Even a `batch` that succeeded would leave the Job exactly there.

So (a) and (b) are both *no*, in this layout. Each has a fix that works with it. Tell the proxy to hold the app back, and tell the proxy to quit when the work is done:

```bash
# [mac]
cat > sidecar-fixed.yaml <<'EOF'
apiVersion: batch/v1
kind: Job
metadata: {name: nightly2}
spec:
  backoffLimit: 0
  template:
    metadata:
      annotations:
        proxy.istio.io/config: '{"holdApplicationUntilProxyStarts": true}'
    spec:
      restartPolicy: Never
      containers:
      - name: batch
        image: nicolaka/netshoot
        command: ["sh","-c","curl -s -o /dev/null -w 'batch call: %{http_code}\\n' -m 5 http://web.shop; curl -s -X POST localhost:15020/quitquitquit; echo; echo quit-sent"]
---
apiVersion: v1
kind: Pod
metadata:
  name: patient
  annotations:
    proxy.istio.io/config: '{"holdApplicationUntilProxyStarts": true}'
spec:
  restartPolicy: Never
  containers:
  - name: patient
    image: nicolaka/netshoot
    command: ["sh","-c","curl -s -o /dev/null -w 'first call: %{http_code}\\n' -m 5 http://web.shop; echo exit=$?"]
EOF
kubectl apply -n shop -f sidecar-fixed.yaml
sleep 40
kubectl get pod patient -n shop -o jsonpath='containers={.spec.containers[*].name}{"\n"}'
kubectl logs patient -n shop -c patient
kubectl get job nightly2 -n shop
kubectl logs job/nightly2 -n shop -c batch
```

```
containers=istio-proxy patient
first call: 200
exit=0
NAME       STATUS     COMPLETIONS   DURATION   AGE
nightly2   Complete   1/1           4s         40s
batch call: 200
OK
quit-sent
```

The annotation is a Pod annotation that the injector reads, and its visible effect is in the first line: `istio-proxy` now comes *first* in `containers`, and the app waits for it. `POST /quitquitquit` is a request to the proxy's agent (port 15020, the one 09b's table listed) meaning "you can stop now"; `OK` is its reply, and with that the Job completes. Both are workarounds for something a native sidecar does for you, which is why you prefer native mode whenever your Kubernetes supports it.

Put the cluster back to the default before going on, and clear the test workloads:

```bash
# [mac]
helm upgrade istiod istio-1.31.2/manifests/charts/istio-control/istio-discovery -n istio-system \
  --set pilot.resources.requests.memory=256Mi --wait
kubectl delete job nightly nightly2 -n shop --now; kubectl delete pod eager patient -n shop --now
sleep 25
```

### A name that switches features on

A mesh proxy can carry the bytes of any TCP connection. It can do the clever things (per-request metrics, retries, routing by path) only if it knows the traffic is HTTP, and `istiod` tells it by reading the **port name** on the Service: `http` (or a name starting `http-`) means HTTP, and `tcp-…` means opaque TCP. This is **protocol detection by name**. Make a second Service to the same Pods, differing only in the name, and send three calls to each:

```bash
# [mac]
kubectl apply -n shop -f - <<'EOF'
apiVersion: v1
kind: Service
metadata: {name: web-tcp}
spec:
  selector: {app: web}
  ports: [{port: 80, name: tcp-web}]
EOF
kubectl delete pod client -n shop --now
kubectl run client -n shop --image=nicolaka/netshoot -- sleep 86400
kubectl wait -n shop --for=condition=Ready pod/client --timeout=120s
for i in 1 2 3; do
  kubectl exec -n shop client -c client -- curl -s -o /dev/null http://web
  kubectl exec -n shop client -c client -- curl -s -o /dev/null http://web-tcp
done
kubectl exec -n shop client -c istio-proxy -- pilot-agent request GET stats 2>/dev/null \
  | grep -E '^istiocustom.istio_(requests|tcp_connections_opened)_total' \
  | grep -o 'destination_service\.[a-z.-]*\|istio_[a-z_]*total\|: [0-9]*$' | paste - - - | sort -u
```

The `client` Pod is recreated so that its counters start from zero. The last pipeline pulls three things out of each long counter line: the metric name, the destination Service, and the count.

```
istio_requests_total	destination_service.web.shop.svc.cluster.local.destination	: 3
istio_tcp_connections_opened_total	destination_service.web-tcp.shop.svc.cluster.local.destination	: 3
```

Same Pods, same three requests each, two different metrics:

| Port name | Treated as | Counter produced |
|---|---|---|
| `http` | HTTP | `istio_requests_total`: one per *request* |
| `tcp-web` | opaque TCP | `istio_tcp_connections_opened_total`: one per *connection* |

That answers (c). The per-request counter is what 09d's metrics and canary decisions read, and a port named `tcp-web` does not produce it. Nothing warns you: it is a typo you cannot see in the application. (Retries and path routing also depend on the protocol being HTTP; lesson 09d uses them, and starts by checking port names.)

### The bill

Two numbers answer (d). First, latency, with a plain nginx in an unmeshed namespace as the baseline. Each run is a warm-up call then 100 timed calls, from a Pod of the same kind:

```bash
# [mac]
kubectl create namespace plain
kubectl create deployment webp -n plain --image=nginx:1.27-alpine --port=80
kubectl expose deployment webp -n plain --port=80
kubectl run probe -n plain --image=nicolaka/netshoot -- sleep 86400
kubectl rollout status deploy/webp -n plain; kubectl wait -n plain --for=condition=Ready pod/probe --timeout=60s
run() { kubectl exec -n $1 $2 -c $3 -- sh -c "curl -s -o /dev/null http://$4; for i in \$(seq 100); do curl -s -o /dev/null -w '%{time_total}\n' http://$4; done" \
  | awk '{s+=$1} END {printf "%.2f ms average over %d calls\n", s/NR*1000, NR}'; }
for r in 1 2 3; do echo -n "plain:  "; run plain probe probe webp.plain; echo -n "meshed: "; run shop client client web.shop; done
```

```
plain:  2.78 ms average over 100 calls
meshed: 3.07 ms average over 100 calls
plain:  2.23 ms average over 100 calls
meshed: 2.97 ms average over 100 calls
plain:  2.36 ms average over 100 calls
meshed: 3.18 ms average over 100 calls
```

The meshed call is **0.3 to 0.8 ms slower** across three runs of the same shape (about a quarter slower): an extra hop through two proxies, on a laptop cluster where a call takes a couple of milliseconds to start with. Your numbers will differ in size and agree in direction. On a call that does 200 ms of real work, the same half millisecond is invisible.

Second, memory, from the container runtime on the node (`workingSetBytes` is the memory a container is actively holding, measured at rest):

```bash
# [mac]
NODE=$(kubectl get pod -n shop -l app=web -o jsonpath='{.items[0].spec.nodeName}')
docker exec $NODE crictl stats -o json | python3 -c '
import json,sys
for s in json.load(sys.stdin)["stats"]:
    a=s["attributes"]
    if a["labels"].get("io.kubernetes.pod.namespace")=="shop" and "memory" in s:
        print(a["labels"]["io.kubernetes.pod.name"][:14].ljust(14), a["metadata"]["name"].ljust(12), round(int(s["memory"]["workingSetBytes"]["value"])/1e6,1), "MB")'
```

```
client         istio-proxy  29.6 MB
client         client       0.7 MB
web-6fc8dd78c4 istio-proxy  29.1 MB
web-6fc8dd78c4 web          8.5 MB
```

Each `istio-proxy` holds about **29 MB**, more than three times the nginx it sits beside, and about forty times the idle `client`. That is per Pod: a hundred Pods carry about 3 GB of proxies before the control plane. It is idle memory on a mesh of three Pods, so treat it as a floor.

### The alternatives, described and not run

A per-Pod proxy is one answer to "put the proxy where the traffic is". Two others exist, and this lesson did not run them:

| Approach | Where the proxy lives | What it costs |
|---|---|---|
| Sidecar (this lesson) | one per Pod, in the Pod | memory per Pod, ordering problems, every Pod must be recreated to change the proxy |
| Ambient mode | one `ztunnel` (a small per-node agent that does identity and encryption) on each node, plus optional *waypoint* proxies (an ordinary proxy deployed for the HTTP features) | no container per Pod, but a node component that all traffic depends on |
| eBPF dataplane (Cilium, Act X 09) | in the kernel, with an optional proxy | very little per Pod; fewer HTTP features without the proxy |

Choosing among them trades those costs against the features you need. You now have measured numbers for the first row.

### Tear it down

```bash
# [mac]
kubectl delete namespace shop plain
helm uninstall istiod istio-base -n istio-system
kubectl delete namespace istio-system
kubectl get crd -o name | grep istio.io | xargs kubectl delete   # helm leaves a chart's CRDs behind
rm -rf istio-1.31.2 sidecar-tests.yaml sidecar-fixed.yaml
```

> **Check yourself**
>
> 1. A Job in a meshed namespace stays `Running 0/1` after its work finished. Which container is still running, and why does that stop the Job?
> 2. An app logs `connection refused` on its first call after every deploy and succeeds on the retry. What is the order of events, and what are two fixes?
> 3. A team's Service port is named `tcp-web`. Which metric do they not get, and what do they get instead?
> 4. What does a native sidecar change, in terms of the kubelet's ordering of containers?
> 5. In the latency numbers, why can half a millisecond be "a quarter slower" and also "nothing"?

> **You understand this when you can** reproduce the Job that never finishes and say which container keeps it alive; say what a native sidecar changes and why it removes both the startup and the shutdown problem; read a port name as a switch for protocol features; and say what a sidecar costs in latency and memory, with the numbers measured here as an example.

**New words:** native sidecar · protocol detection · ambient mode

**Not in this lesson:** running ambient mode or an eBPF dataplane; and what the mesh is *for* once you have paid for it (09d).

**Where you are now:** you have seen both ends of the sidecar's life go wrong, fixed them two ways, and put a price on it: about half a millisecond a call and about 30 MB a Pod.

**Which raises:** if you accept that price, what do you get that you could not do without it? **Can you send ten per cent of real customers to a new version of a service and take it back in seconds, without touching the application?**

---

↑ **[Act X overview](README.md)** · Prev: **[A proxy beside every Pod](09b-a-proxy-beside-every-pod.md)** · Next: **[What the mesh is for](09d-what-the-mesh-is-for.md)** →
