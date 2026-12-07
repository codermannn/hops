# Watching an app without touching it

Here is the situation. The platform's on-call dashboard (Act XI 05c) needs request rate, errors and duration for every service, and a trace when one is slow. The catalogue team owns two services, `catalogue` and `pricing`, and won't add instrumentation this quarter: no metrics endpoint, no OpenTelemetry, no `traceparent`. The platform still needs the numbers.

Act XI got every signal by changing the app. This lesson gets them with no change at all, from probes on the node.

> **Predict first —** commit to an answer for each.
> **(a)** A tool beside the apps, with probes in the kernel and on libraries, watches every HTTP request they handle. What can it learn about each one: the method, the path, the status, the duration? The user who sent it?
> **(b)** `catalogue` calls `pricing`, which runs on the other node. Will the tool's records of the two form one trace?
> **(c)** If they don't, what would the tool have to do to join them, and what would that change?

### The map: an instrumenter made of this act's probes

**Beyla** (Grafana's distribution of OpenTelemetry eBPF Instrumentation (OBI), hence its programs' `obi_…` names) is a program you run on each node. It finds processes to watch, attaches probes to them, rebuilds each HTTP request from what it sees and reports the result as metrics and spans. That's **eBPF auto-instrumentation**:

| What | With | Lesson |
|---|---|---|
| each request and response, as the process reads and writes its socket | kprobes in the kernel | 01 |
| HTTPS through OpenSSL, before encryption | uprobes on `libssl` | 02b |
| Go's requests and TLS | uprobes on Go's own functions | 02b |
| *(optional)* a trace header in outgoing requests | programs that rewrite what a socket sends | this one |

### The bench

The same `netlab` cluster. `catalogue.py` answers `GET /items/<id>`, asking `pricing` for each price, and fails one request in ten. `pricing.py` is slow one time in four. Neither imports anything beyond Python's standard library. `catalogue` runs on the first node (`$A`, here `netlab-control-plane`) and `pricing` on the last (`$B`, `netlab-worker`), so that the call between them crosses nodes; `nodeName` places a Pod directly, skipping the scheduler and so the control plane's taint. `shopper` sends ten requests a second. (The `\$` in its command stops the shell expanding `$((…))` inside the unquoted heredoc, which has to be unquoted so that `$A` and `$B` do expand.)

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act12.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
mkdir -p untouched && cd untouched
cat >| catalogue.py <<'EOF'
import http.server, json, random, time, urllib.request

class Catalogue(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        item = self.path.rsplit("/", 1)[-1]
        price = urllib.request.urlopen(f"http://pricing/price/{item}").read()   # one call to pricing
        if random.random() < 0.1:                                               # 1 in 10 fails
            self.send_response(500); self.end_headers(); return
        body = json.dumps({"item": item, "price": json.loads(price)}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass

http.server.ThreadingHTTPServer(("", 8080), Catalogue).serve_forever()
EOF
cat >| pricing.py <<'EOF'
import http.server, random, time

class Pricing(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        time.sleep(random.choice([0.01, 0.01, 0.01, 0.3]))                      # 1 in 4 is slow
        self.send_response(200); self.end_headers(); self.wfile.write(b"9.99")
    def log_message(self, *a): pass

http.server.ThreadingHTTPServer(("", 8080), Pricing).serve_forever()
EOF
A=$(kubectl get nodes -o jsonpath='{.items[0].metadata.name}')
B=$(kubectl get nodes -o jsonpath='{.items[-1:].metadata.name}')
kubectl create configmap shop --from-file=catalogue.py --from-file=pricing.py
kubectl apply -f - <<EOF
apiVersion: apps/v1
kind: Deployment
metadata: {name: catalogue}
spec:
  selector: {matchLabels: {app: catalogue}}
  template:
    metadata: {labels: {app: catalogue}}
    spec:
      nodeName: $A
      containers:
      - {name: c, image: python:3.12-slim, command: [python3, /app/catalogue.py], volumeMounts: [{name: app, mountPath: /app}]}
      volumes: [{name: app, configMap: {name: shop}}]
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: pricing}
spec:
  selector: {matchLabels: {app: pricing}}
  template:
    metadata: {labels: {app: pricing}}
    spec:
      nodeName: $B
      containers:
      - {name: c, image: python:3.12-slim, command: [python3, /app/pricing.py], volumeMounts: [{name: app, mountPath: /app}]}
      volumes: [{name: app, configMap: {name: shop}}]
---
apiVersion: v1
kind: Service
metadata: {name: catalogue}
spec: {selector: {app: catalogue}, ports: [{port: 80, targetPort: 8080}]}
---
apiVersion: v1
kind: Service
metadata: {name: pricing}
spec: {selector: {app: pricing}, ports: [{port: 80, targetPort: 8080}]}
---
apiVersion: v1
kind: Pod
metadata: {name: shopper}
spec:
  containers:
  - name: c
    image: nicolaka/netshoot
    command: [sh, -c, 'while true; do curl -s -o /dev/null http://catalogue/items/\$((RANDOM % 500)); sleep 0.1; done']
EOF
kubectl rollout status deploy/catalogue deploy/pricing --timeout=180s
kubectl wait --for=condition=Ready pod/shopper --timeout=180s
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse.) The outputs below came from a run in a namespace called `hops-verify`. Where yours says `default`, that's the only difference.

Beyla gets its own namespace, as tools like it usually do. Mind the two file names: `beyla.yml` (ending `yml`) is Beyla's own configuration, and `beyla.yaml` holds the Kubernetes objects. The configuration says: watch any process listening on port 8080, name what it sees after Pods and Deployments, serve metrics on port 9400 and print every span to its log. `beyla.yaml` is a read-only `ClusterRole` for those names, and a DaemonSet that runs Beyla on every node, privileged and in the node's process and network namespaces, with the node's tracing filesystem and cgroups mounted. `ClusterFirstWithHostNet` keeps cluster DNS working for a Pod on the node's network. Lesson 06 measures what an eBPF tool needs at the least; this DaemonSet takes everything, as such tools usually do.

```bash
# [mac]
cat >| beyla.yml <<'EOF'
discovery:
  instrument:
    - open_ports: 8080              # any process listening on 8080
attributes:
  kubernetes: {enable: true}        # label what it sees with Pod and Deployment names
prometheus_export: {port: 9400}
trace_printer: text                 # also print every span to Beyla's log
EOF
cat >| beyla.yaml <<'EOF'
apiVersion: v1
kind: ServiceAccount
metadata: {name: beyla}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata: {name: beyla}
rules:                                  # read-only, to put names on what it sees
- {apiGroups: [apps], resources: [replicasets], verbs: [list, watch]}
- {apiGroups: [""], resources: [pods, services, nodes], verbs: [list, watch]}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata: {name: beyla}
roleRef: {apiGroup: rbac.authorization.k8s.io, kind: ClusterRole, name: beyla}
subjects: [{kind: ServiceAccount, name: beyla, namespace: beyla}]
---
apiVersion: apps/v1
kind: DaemonSet
metadata: {name: beyla}
spec:
  selector: {matchLabels: {app: beyla}}
  template:
    metadata: {labels: {app: beyla}}
    spec:
      serviceAccountName: beyla
      tolerations: [{operator: Exists}]   # every node, the control plane too
      hostPID: true                       # see every process on the node
      hostNetwork: true                   # and the node's own interfaces
      dnsPolicy: ClusterFirstWithHostNet
      containers:
      - name: beyla
        image: grafana/beyla:3.40.0
        env: [{name: BEYLA_CONFIG_PATH, value: /config/beyla.yml}]
        securityContext: {privileged: true}
        volumeMounts:
        - {name: config, mountPath: /config}
        - {name: tracing, mountPath: /sys/kernel/tracing}
        - {name: cgroup, mountPath: /sys/fs/cgroup}
      volumes:
      - {name: config, configMap: {name: beyla}}
      - {name: tracing, hostPath: {path: /sys/kernel/tracing}}
      - {name: cgroup, hostPath: {path: /sys/fs/cgroup}}
EOF
kubectl create namespace beyla
kubectl -n beyla create configmap beyla --from-file=beyla.yml
kubectl -n beyla apply -f beyla.yaml
kubectl -n beyla rollout status ds/beyla --timeout=300s
sleep 60
kubectl -n beyla logs -l app=beyla --tail=-1 | grep 'instrumenting process' | grep -o 'type=[a-z]* service=[a-z-]*'
kubectl debug node/$A --profile=sysadmin --image=nicolaka/netshoot -- sleep 3600 >/dev/null
sleep 5; DBG=$(kubectl get pods -o name | grep node-debugger | tail -1)
kubectl wait --for=condition=Ready $DBG --timeout=200s >/dev/null
kubectl exec $DBG -- apk add -q bpftool
kubectl exec $DBG -- sh -c "bpftool prog show | grep -E '^[0-9]+: ' | awk '{print \$2}' | sort | uniq -c | sort -rn"
kubectl exec $DBG -- sh -c "bpftool prog show | grep -E '^[0-9]+: ' | awk '{print \$4}' | grep -i -E 'tcp|sock|ssl|http|go_' | sort | uniq -c | sort -rn | head -12"
kubectl delete $DBG >/dev/null
```

```
serviceaccount/beyla created
clusterrole.rbac.authorization.k8s.io/beyla created
clusterrolebinding.rbac.authorization.k8s.io/beyla created
daemonset.apps/beyla created
Waiting for daemon set "beyla" rollout to finish: 0 of 2 updated pods are available...
Waiting for daemon set "beyla" rollout to finish: 1 of 2 updated pods are available...
daemon set "beyla" successfully rolled out
type=python service=pricing
type=python service=catalogue
    190 kprobe
    107 cgroup_device
      7 cgroup_skb
      6 socket_filter
      2 tracing
      2 tracepoint
      2 lsm
      4 obi_protocol_tcp
      4 obi_protocol_http2_grpc_handle_start_frame_server_huffscan
      4 obi_protocol_http2_grpc_handle_start_frame_server_huffman
      4 obi_protocol_http2_grpc_handle_start_frame_server_finalize
      4 obi_protocol_http2_grpc_handle_start_frame_server_commit
      4 obi_protocol_http2_grpc_handle_start_frame_server
      4 obi_protocol_http2_grpc_handle_start_frame
      4 obi_protocol_http2_grpc_handle_end_frame
      4 obi_protocol_http2_grpc_frames
      4 obi_protocol_http2
      4 obi_protocol_http
      4 obi_continue_protocol_http_tp
```

It found both Python processes, by the port they listen on, and named each after its Deployment, following each Pod's owner to its ReplicaSet and the ReplicaSet's owner to the Deployment, which is why the `ClusterRole` reads ReplicaSets. (`service=` is Beyla's name for what it watches, OpenTelemetry's "service", which here happens to match the Kubernetes Services.) The two lists are lesson 02's `bpftool` view of the first node with Beyla running. Lesson 02 found two programs of type `kprobe` on a fresh node; now there are 190, a type that covers uprobes too. Six socket filters copy what passes through sockets. By name, the `obi_protocol_…` programs are the parsers that rebuild HTTP, HTTP/2 and gRPC requests from those bytes, inside the kernel. (`sleep 60` lets traffic build up.)

### Request rate, errors and duration, with nothing changed

Beyla serves Prometheus metrics, so Act XI 04's Prometheus could scrape it. Read them directly instead, from the first node's Beyla. With `hostNetwork`, a Beyla Pod's address is its node's, so the `awk` picks the Pod by its node (column 7) and takes its address (column 6). The first number is how many lines of `http_` metrics it serves; the rest is the request counter, with only three of its labels kept:

```bash
# [mac]
BEYLA_A=$(kubectl -n beyla get pods -o wide | awk -v n=$A '$7 == n {print $6}')
BEYLA_B=$(kubectl -n beyla get pods -o wide | awk -v n=$B '$7 == n {print $6}')
metrics() { kubectl exec shopper -- curl -s $1:9400/metrics; }
metrics $BEYLA_A | grep -c '^http_'
metrics $BEYLA_A | grep '^http_server_request_duration_seconds_count' | grep -o 'http_response_status_code="[0-9]*"\|http_route="[^"]*"\|k8s_deployment_name="[^"]*"\|} [0-9]*' | paste - - - -
```

```
132
http_response_status_code="200"	http_route="/items/*"	k8s_deployment_name="catalogue"	} 326
http_response_status_code="500"	http_route="/items/*"	k8s_deployment_name="catalogue"	} 44
```

The three signals of Act XI 05c's RED (rate, errors, duration) are all here. Each counter is requests, split by status code, route and Deployment, so the rate is how fast the counter grows and the errors are the `500` row: 44 of 370, about one in ten by chance, visible without a line of `catalogue`'s code. Notice `http_route="/items/*"`. Beyla saw paths such as `/items/317`, and guessed that the number is an ID, so up to 500 different paths became one route. Without that guess, every item would be its own series.

Duration is a histogram. `pricing`'s, from the last node:

```bash
# [mac]
metrics $BEYLA_B | grep '^http_server_request_duration_seconds_bucket' | sed -E 's/.*le="([^"]+)".*\} /le=\1  /'
```

```
le=0  0
le=0.005  0
le=0.01  0
le=0.025  292
le=0.05  292
le=0.075  292
le=0.1  292
le=0.25  292
le=0.5  385
le=0.75  385
le=1  385
le=2.5  385
le=5  385
le=7.5  385
le=10  385
le=+Inf  385
```

292 of 385 requests finished within 25 milliseconds (a 10 ms sleep plus Python's own time is just over 10) and the other 93 between 250 and 500 (385, not 370, because this was read a moment later): `pricing`'s one-in-four sleep, read from outside. That answers (a). The path, status and duration come from the bytes on the socket. The user does not: Beyla records what HTTP itself says about a request (its method, path, status, sizes and timing), and who the user is is whatever the app decides a token means. Nothing in these metrics, or the spans below, says who asked.

### One trace, or two?

Beyla's log prints each span: its type, status, path, Deployment and duration, the size of the request, and its `traceparent` fields (Act XI 06): the trace, the span, and the span's parent. `spans` is a shell function that cuts each of a node's log lines down to those fields, so read its `sed` as a filter, not as something to learn. One warning before reading: `traceparent=` in Beyla's log is Beyla's own bookkeeping, IDs it made up and kept. It doesn't mean a header was sent. Take one `/items` request on the first node and look for its trace on both:

```bash
# [mac]
spans() { kubectl -n beyla logs $(kubectl -n beyla get pods -o wide | awk -v n=$1 '$7 == n {print $1}') | grep -E 'HTTP(Client)?\(' | sed -E 's/^[^(]*\(([^[]+)\[[^]]*\]\) ([A-Za-z]+)\(subType=0\) ([0-9]+) GET ([^(]+)\([^)]*\) .*contentLen:([0-9]+B).* svc=\[([^] ]+) [^]]*\] traceparent=\[00-([0-9a-f]+)-([0-9a-f]+)\[([0-9a-f]+)\]-..\]/\2 \3 \4 \6 took=\1 request=\5 trace=\7 span=\8 parent=\9/'; }
T=$(spans $A | grep '^HTTP 200 /items/' | tail -1 | grep -o 'trace=[0-9a-f]*' | cut -d= -f2)
echo "on $A, trace $T:"; spans $A | grep $T
echo "on $B, trace $T:"; spans $B | grep -c $T || true
echo "on $B, the latest pricing span:"; spans $B | tail -1
```

```
on netlab-control-plane, trace 6cb10ab4cbea1cb8d4d8f87d81030a2a:
HTTPClient 200 /price/132 hops-verify/catalogue took=300.823083ms request=120B trace=6cb10ab4cbea1cb8d4d8f87d81030a2a span=f1afc70458538010 parent=4677581d05fea8f1
HTTP 200 /items/132 hops-verify/catalogue took=301.948209ms request=82B trace=6cb10ab4cbea1cb8d4d8f87d81030a2a span=4677581d05fea8f1 parent=0000000000000000
on netlab-worker, trace 6cb10ab4cbea1cb8d4d8f87d81030a2a:
0
on netlab-worker, the latest pricing span:
HTTP 200 /price/62 hops-verify/pricing took=10.515458ms request=119B trace=fb642d3548a7d57723354d15ebb9d87a span=be8907cad7151f66 parent=0000000000000000
```

On the first node, one trace holds two spans: `catalogue`'s span for the request it received, whose parent is all zeros because it starts the trace, and the span for its call to `pricing`, whose parent is the first. This request was a slow one: 300 ms, nearly all of it spent waiting for `pricing`. Beyla joined the two because it saw both in one process. On the last node, nothing has that trace ID (the `0`; `|| true` because `grep -c` errors when it counts nothing), and `pricing`'s latest span starts a trace of its own, with parent `0000000000000000`. That answers (b): two traces. It's Act XI 06's two traces again, for the same reason. No `traceparent` header crossed the wire, because neither service writes one, so the last node's Beyla had nothing to link to.

Beyla can write it. **Context propagation**, here, means Beyla carrying the trace from one service to the next itself. `all` turns on both of its methods: a `traceparent` header added to each outgoing HTTP request, and the same IDs in a TCP option. It needs the node's network namespace, cgroups and tracing filesystem for that, which is why the DaemonSet already has them: it attaches programs to sockets through the cgroups, and without the tracing filesystem it refuses, logging that a kernel bug could stall applications. Beyla reads its configuration only when it starts, hence the restart; `--dry-run=client -o yaml | kubectl apply` rewrites the ConfigMap from the edited file. Turn it on (kubectl's warning only notes that the ConfigMap was first created, not applied, and is harmless):

```bash
# [mac]
echo 'ebpf: {context_propagation: all}   # write traceparent into outgoing requests' >> beyla.yml
kubectl -n beyla create configmap beyla --from-file=beyla.yml --dry-run=client -o yaml | kubectl -n beyla apply -f -
kubectl -n beyla rollout restart ds/beyla
kubectl -n beyla rollout status ds/beyla --timeout=300s
sleep 60
T=$(spans $B | grep '^HTTP 200 /price/' | tail -5 | head -1 | grep -o 'trace=[0-9a-f]*' | cut -d= -f2)
echo "on $A, trace $T:"; spans $A | grep $T
echo "on $B, trace $T:"; spans $B | grep $T
```

```
Warning: resource configmaps/beyla is missing the kubectl.kubernetes.io/last-applied-configuration annotation which is required by kubectl apply. kubectl apply should only be used on resources created declaratively by either kubectl create --save-config or kubectl apply. The missing annotation will be patched automatically.
daemonset.apps/beyla restarted
Waiting for daemon set "beyla" rollout to finish: 0 out of 2 new pods have been updated...
Waiting for daemon set "beyla" rollout to finish: 0 out of 2 new pods have been updated...
Waiting for daemon set "beyla" rollout to finish: 1 out of 2 new pods have been updated...
Waiting for daemon set "beyla" rollout to finish: 1 out of 2 new pods have been updated...
Waiting for daemon set "beyla" rollout to finish: 1 of 2 updated pods are available...
daemon set "beyla" successfully rolled out
on netlab-control-plane, trace d73879486962ff04d36ad219887c1f53:
HTTPClient 200 /price/396 hops-verify/catalogue took=10.794417ms request=120B trace=d73879486962ff04d36ad219887c1f53 span=d967a44eca392517 parent=3cf60b9834f54fd7
HTTP 500 /items/396 hops-verify/catalogue took=11.826ms request=82B trace=d73879486962ff04d36ad219887c1f53 span=3cf60b9834f54fd7 parent=0000000000000000
on netlab-worker, trace d73879486962ff04d36ad219887c1f53:
HTTP 200 /price/396 hops-verify/pricing took=10.586875ms request=190B trace=d73879486962ff04d36ad219887c1f53 span=a720c3e41c2e3e25 parent=d967a44eca392517
```

One trace across both nodes: `pricing`'s span now has a parent, `d967a44eca392517`, which is `catalogue`'s client span. This request happens to be one of `catalogue`'s failures: `pricing` answered `200`, then `catalogue` returned `500`, and the trace shows exactly that. And the request `pricing` received grew from 120 bytes to 190 (`request=`). That's the `traceparent` header, written into `catalogue`'s request by Beyla, inside the kernel. That answers (c): to join the traces, the tool had to change the traffic. The header can be added only to unencrypted HTTP: a uprobe on `libssl` (lesson 02b) can read the plain text, but this method writes into what the socket sends, and that's already encrypted. The TCP option, an optional field in the TCP header beside its flags, survives encryption, but it's lost wherever a new connection is opened, such as a mesh sidecar (Act X 09b) or a proxy. A Service's DNAT keeps the same connection, so it doesn't lose it.

### What it cannot see

| You want | Beyla gives | Because |
|---|---|---|
| request rate, errors, duration per route | yes | it reads every request and response on the socket |
| which item, which user | `/items/*`, and no user | it records HTTP's own fields; who the user is, the app or a gateway decides (Act XI 06c) |
| why `pricing` took 300 ms | one span, empty inside | it sees a request arrive and the answer leave, not the code between (Act XI 06) |
| one trace across nodes | only by rewriting requests | the header has to cross the wire |
| a log line for a trace | nothing | the app has to write the trace ID into its logs (Act XI 06b) |
| TLS from a library it has no probe for | nothing inside | lesson 02b's limit: a uprobe needs a known function |

So eBPF auto-instrumentation is the right first layer for a service nobody instrumented, not a replacement for instrumentation: RED for everything on day one, and which hop is slow, but not why.

### Tear it down

```bash
# [mac]
kubectl delete namespace beyla
kubectl delete clusterrole/beyla clusterrolebinding/beyla
kubectl delete deploy/catalogue deploy/pricing svc/catalogue svc/pricing pod/shopper configmap/shop
kubectl get all
cd .. && rm -rf untouched
```

```
Warning: deleting cluster-scoped resources, not scoped to the provided namespace
Warning: deleting cluster-scoped resources, not scoped to the provided namespace
clusterrole.rbac.authorization.k8s.io "beyla" deleted
clusterrolebinding.rbac.authorization.k8s.io "beyla" deleted
NAME                           READY   STATUS   RESTARTS   AGE
pod/pricing-776dbdd57b-6g6js   0/1     Error    0          3m53s
```

The two warnings appear only because this run passed a namespace; in `default` you won't see them. A Pod can show `Error` for a few seconds while it is killed. Run `kubectl get all` again, and only `service/kubernetes` should be left.

> **Check yourself**
>
> 1. Which of this act's probe types does Beyla use, and what does each give it?
> 2. How did Beyla report `/items/*` when every request had a different path, and why does that matter for metrics?
> 3. Why were `catalogue`'s and `pricing`'s spans two traces at first, and why did `catalogue`'s own two spans join?
> 4. What did context propagation change about `catalogue`'s requests, and where can't it work?
> 5. Name three things the platform still can't learn about these services without the team changing their code.

> **You understand this when you can** deploy eBPF auto-instrumentation and read request rate, errors and duration for a service nobody instrumented; explain why its traces break across nodes and what joining them costs; and list what it can never see from outside the process.

**New words:** eBPF auto-instrumentation · Beyla · context propagation

**Where you are now:** you can give every service RED metrics and traces of each request between services without touching its code, and say exactly where that view ends.

**Which raises:** Beyla ran privileged, in the node's process and network namespaces, with the node's cgroups and tracing filesystem mounted, like every tool in this act. **What does an eBPF tool really need from a node, and why does it fail on one laptop and not another?**

---

↑ **[Act XII overview](README.md)** · Prev: **[Who may talk, by identity](04b-who-may-talk.md)** · Next: **[The limits](06-the-limits.md)** →
