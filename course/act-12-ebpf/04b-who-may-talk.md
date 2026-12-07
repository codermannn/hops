# Who may talk, by identity

Here is the situation. At 02:00 something tried to reach the `web` service and was refused by a NetworkPolicy. The security team asks the morning after: *what* was it, and was it refused every time? On a cluster where policy is enforced by addresses, the answer is a counter and an IP address, and by morning the Pod that held that address may be gone, its address reused by something else. On this act's Cilium cluster, there isn't even an address rule to count.

Act V 07 wrote NetworkPolicies, and found kindnet enforcing them with a set of Pod addresses. Lesson 04 found that Cilium keeps Services in maps, not rules. This lesson opens how Cilium decides who may talk to whom, and how to see what it refused.

> **Predict first —** commit to an answer for each.
> **(a)** Cilium's policy has to keep working although Pod addresses change every time a Pod restarts. What could it decide on instead of the address?
> **(b)** A connection is refused by policy on this cluster. Which of `iptables-save`, `nft list ruleset` and `conntrack -L` shows anything about it?
> **(c)** Recording every flow, with names, so that you can answer the security team: what does it cost, and how far back does it go?

### The map: decisions by number

| | By address (kindnet's set, Calico's rules) | Cilium |
|---|---|---|
| a policy matches | Pod addresses | a **security identity**: a number for a set of labels |
| a Pod restarts with a new address | the address in the set or rule is replaced | its identity stays the same |
| a refusal is recorded in | a counter, at best | Hubble's flow log, if it's on |
| connections are tracked in | the kernel's conntrack | Cilium's own map |

Two numbers per Pod are easy to confuse here:

| Number | Means | Changes when |
|---|---|---|
| endpoint ID | Cilium's name for one Pod on one node (not a Service's endpoints) | the Pod is recreated |
| identity | the number for the Pod's set of labels, the same on every node | the labels change |

### The bench

The `ebpf` cluster from lesson 04, which has Hubble off. Start from the directory that holds `cilium-datapath`. Three Pods on the worker node, so that everything below is on one node's agent: `web`, behind a Service, and two would-be callers, `frontend` and `client`. `conn.py` is lesson 04's: it opens 5,000 connections to a port where nothing listens, one SYN and one reset each, and prints the average time. `cil` runs a command in the Cilium agent on the worker node. It's a function rather than lesson 04's `$CIL` variable because turning Hubble on below replaces the agent Pod, and the function finds the new one each time. In a new terminal, run this block again.

```bash
# [mac]
cd cilium-datapath
export KUBECONFIG="${TMPDIR:-/tmp}/ebpf.kubeconfig"
PIN='{"spec":{"nodeName":"ebpf-worker"}}'
kubectl run web --image=python:3.12-slim --labels=app=web --overrides="$PIN" -- python3 -m http.server 8080
kubectl expose pod web --port=80 --target-port=8080
kubectl run frontend --image=python:3.12-slim --labels=app=frontend --overrides="$PIN" -- sleep 3600
kubectl run client --image=python:3.12-slim --labels=app=client --overrides="$PIN" -- sleep 3600
kubectl wait --for=condition=Ready pod/web pod/frontend pod/client --timeout=300s
kubectl cp conn.py frontend:/conn.py
SVC=$(kubectl get svc web -o jsonpath='{.spec.clusterIP}')
WEB=$(kubectl get pod web -o jsonpath='{.status.podIP}')
cil() { kubectl -n kube-system exec $(kubectl -n kube-system get pods -l k8s-app=cilium --field-selector spec.nodeName=ebpf-worker -o name) -c cilium-agent -- "$@"; }
```

### Identity, by hand

Cilium calls each Pod an *endpoint*, and gives it a number. Ask for the endpoints, the identity objects, and the map that turns an address into an identity:

```bash
# [mac]
cil cilium-dbg endpoint list | awk 'BEGIN {print "ENDPOINT IDENTITY LABELS IPv4"} /app=/ {print $1, $4, $5, $6}' | column -t
kubectl get ciliumidentities -o custom-columns=ID:.metadata.name,LABELS:.security-labels | grep -E '^ID|app:web' | cut -c1-120
cil cilium-dbg bpf ipcache get $WEB
```

```
ENDPOINT  IDENTITY  LABELS            IPv4
808       27244     k8s:app=frontend  10.244.1.212
824       9277      k8s:app=client    10.244.1.215
2740      48032     k8s:app=web       10.244.1.108
ID      LABELS
48032   map[k8s:app:web k8s:io.cilium.k8s.namespace.labels.kubernetes.io/metadata.name:default k8s:io.cilium.k8s.policy.
10.244.1.108 maps to identity identity=48032 encryptkey=0 tunnelendpoint=0.0.0.0 flags=<none>
```

Each Pod has an endpoint ID, an address and an identity, and `web`, `frontend` and `client` have different identities because they have different labels. The table shows only the first label, `app`; the identity object shows the whole set: the `app` label, the namespace and its labels, the cluster, and (past the cut) the service account. The agent writes each new identity to the API server as a `CiliumIdentity` object, and every node's agent reads them, which is how every node agrees on the numbers. The last line is the **ipcache**, the map that turns a packet's source address into its identity: `web`'s address maps to 48032.

Delete `client` and start it again, with the same labels:

```bash
# [mac]
kubectl delete pod client >/dev/null
kubectl run client --image=python:3.12-slim --labels=app=client --overrides="$PIN" -- sleep 3600 >/dev/null
kubectl wait --for=condition=Ready pod/client --timeout=300s >/dev/null
cil cilium-dbg endpoint list | awk 'BEGIN {print "ENDPOINT IDENTITY LABELS IPv4"} /app=client/ {print $1, $4, $5, $6}' | column -t
```

```
ENDPOINT  IDENTITY  LABELS          IPv4
3691      9277      k8s:app=client  10.244.1.125
```

A new endpoint ID and a new address, and the same identity, 9277. That answers (a): Cilium decides by identity. When a packet arrives, the ipcache gives the sender's identity, and the decision is made on that number. Restarts and new replicas change addresses all day, and the decisions don't change.

### A policy as a map

The policy in Act V 07's shape: `web` accepts connections only from Pods labelled `app=frontend`. Then read, with `-n` for numbers, what Cilium made of it:

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: web-from-frontend}
spec:
  podSelector: {matchLabels: {app: web}}
  ingress: [{from: [{podSelector: {matchLabels: {app: frontend}}}]}]
EOF
sleep 5
EP=$(cil cilium-dbg endpoint list | awk '/app=web/ {print $1}')
cil cilium-dbg bpf policy get -n $EP | awk '{print $1, $2, $3}' | column -t
```

```
networkpolicy.networking.k8s.io/web-from-frontend created
POLICY  DIRECTION  IDENTITY
Allow   Ingress    1
Allow   Ingress    27244
Allow   Egress     0
```

`web`'s **policy map** has three rows, by identity. `1` is Cilium's reserved identity for the node itself, which Cilium allows by default so that a kubelet's health checks get through. `27244` is `frontend`'s identity from the first table. `0` on the egress row means any: `web` may send anything. `client`'s 9277 isn't there, so it's refused. Test it, and look for either Pod's address in the node's rules (`grep -c` counts matching lines):

```bash
# [mac]
kubectl exec frontend -- python3 -c "import urllib.request; print('frontend:', urllib.request.urlopen('http://$SVC/', timeout=3).status)"
kubectl exec client -- python3 -c "import urllib.request; print('client:', urllib.request.urlopen('http://$SVC/', timeout=3).status)" 2>&1 | grep -m1 -o 'timed out' || true
FRONT=$(kubectl get pod frontend -o jsonpath='{.status.podIP}')
docker exec ebpf-worker sh -c "iptables-save | grep -c -E '$WEB|$FRONT'; nft list ruleset 2>/dev/null | grep -c -E '$WEB|$FRONT'; true"
```

```
frontend: 200
timed out
0
0
```

`frontend` got its page, and `client`'s request `timed out`: its SYN got no answer at all. The two zeros are `iptables-save` and `nft list ruleset` on the node: neither has a rule with `web`'s or `frontend`'s address. That's the first part of (b). Cilium decided in its program on `web`'s interface, from the map.

### Seeing what was refused: Hubble

**Hubble** is Cilium's flow log. Cilium's programs already see every packet and every decision; Hubble has them report each flow, with both ends' names and identities, and keeps the most recent events on each node in memory. `hubble` is its command-line tool, inside the agent container like `cilium-dbg`. Lesson 04 left Hubble off so that its cost would show. Measure connections from `frontend`, which the policy allows, with Hubble off; turn it on, keeping lesson 04's settings and version (`--reuse-values`); measure again; and see what Hubble kept:

```bash
# [mac]
kubectl exec frontend -- python3 /conn.py $WEB 9999 5000
kubectl exec frontend -- python3 /conn.py $WEB 9999 5000
helm upgrade cilium cilium/cilium --version 1.19.7 --namespace kube-system --reuse-values --set hubble.enabled=true >/dev/null
kubectl -n kube-system rollout status ds/cilium --timeout=300s
sleep 15
kubectl exec frontend -- python3 /conn.py $WEB 9999 5000
kubectl exec frontend -- python3 /conn.py $WEB 9999 5000
cil hubble observe --to-port 9999 --last 2
cil hubble observe --to-port 9999 --last 100000 | wc -l
```

```
5000 new connections to 10.244.1.108:9999, 8 µs each
5000 new connections to 10.244.1.108:9999, 9 µs each
Waiting for daemon set "cilium" rollout to finish: 0 out of 2 new pods have been updated...
Waiting for daemon set "cilium" rollout to finish: 0 out of 2 new pods have been updated...
Waiting for daemon set "cilium" rollout to finish: 1 out of 2 new pods have been updated...
Waiting for daemon set "cilium" rollout to finish: 0 of 2 updated pods are available...
Waiting for daemon set "cilium" rollout to finish: 1 of 2 updated pods are available...
daemon set "cilium" successfully rolled out
5000 new connections to 10.244.1.108:9999, 28 µs each
5000 new connections to 10.244.1.108:9999, 23 µs each
Nov 29 00:29:34.466: default/frontend:59592 (ID:27244) -> default/web:9999 (ID:48032) policy-verdict:none TRAFFIC_DIRECTION_UNKNOWN ALLOWED (TCP Flags: SYN)
Nov 29 00:29:34.466: default/frontend:59592 (ID:27244) -> default/web:9999 (ID:48032) to-endpoint FORWARDED (TCP Flags: SYN)
    2730
```

With Hubble off, 8 or 9 microseconds a connection; with it on, 23 to 28: about three times as much. Hubble recorded these connections, two events each: the policy's verdict on the SYN, then the SYN delivered (`FORWARDED`). Each connection here is one SYN and one reset, the worst case for a cost paid per connection; one that stays open and carries many requests pays it far more rarely. And of the 10,000 connections' events, 2,730 are still there, because Hubble keeps a fixed ring of 4,095 events per node, shared with everything else. That answers (c): about three times the cost of a short connection here, and history measured in events, not hours. The ring had already overwritten most of a few seconds' traffic.

Now repeat `client`'s refused attempt, and ask Hubble:

```bash
# [mac]
kubectl exec client -- python3 -c "import urllib.request; urllib.request.urlopen('http://$SVC/', timeout=3)" >/dev/null 2>&1 || true
cil hubble observe --verdict DROPPED --last 2
cil hubble observe --from-pod default/client --to-pod default/web --last 100000 | awk '/DROPPED/ {d++} /FORWARDED/ {f++} END {print "client to web: dropped", d+0, "forwarded", f+0}'
```

```
Nov 29 00:29:35.879: default/client:40134 (ID:9277) <> default/web:8080 (ID:48032) Policy denied DROPPED (TCP Flags: SYN)
Nov 29 00:29:36.903: default/client:40134 (ID:9277) <> default/web:8080 (ID:48032) policy-verdict:none TRAFFIC_DIRECTION_UNKNOWN DENIED (TCP Flags: SYN)
client to web: dropped 2 forwarded 0
```

| Part of a line | Here | Means |
|---|---|---|
| ends and arrow | `default/client (ID:9277) <> default/web:8080` | both ends by name and identity; `<>` when the packet went nowhere, `->` when it was delivered |
| event | `Policy denied DROPPED` | the packet was thrown away, and why |
| event | `policy-verdict:none … DENIED` | the policy's verdict on it; `none` and `TRAFFIC_DIRECTION_UNKNOWN` are fields this version leaves empty, and can be ignored |
| flags | `TCP Flags: SYN` | which packet of the connection |

The two lines are the same connection's SYN, retried a second later, refused again. Over everything Hubble still holds, `client` reached `web` zero times and was dropped twice. The attempt in the previous section isn't counted: Hubble was off, and it records only while it runs. So the 02:00 question has an answer by name, if Hubble was on at 02:00 and the events are still in the ring. To keep them for a night, they have to be exported to a store, which Hubble's exporter does and this course doesn't run. Allowed traffic looks like this:

```bash
# [mac]
kubectl exec frontend -- python3 -c "import urllib.request; urllib.request.urlopen('http://$SVC/', timeout=3)"
cil hubble observe --from-pod default/frontend --to-port 8080 --last 4
```

```
Nov 29 00:29:38.181: default/frontend:45706 (ID:27244) -> default/web:8080 (ID:48032) policy-verdict:none TRAFFIC_DIRECTION_UNKNOWN ALLOWED (TCP Flags: SYN)
Nov 29 00:29:38.181: default/frontend:45706 (ID:27244) -> default/web:8080 (ID:48032) to-endpoint FORWARDED (TCP Flags: SYN)
Nov 29 00:29:38.181: default/frontend:45706 (ID:27244) -> default/web:8080 (ID:48032) to-endpoint FORWARDED (TCP Flags: ACK)
Nov 29 00:29:38.182: default/frontend:45706 (ID:27244) -> default/web:8080 (ID:48032) to-endpoint FORWARDED (TCP Flags: ACK, PSH)
```

The verdict, `ALLOWED`, then each packet delivered with `->`: the SYN, and the first ACKs of the request. Only four are shown (`--last 4`); the connection's close follows.

### What Act III's and IV's tools no longer see

A debug Pod on the node, sharing its network as in lessons 01 and 04, runs `conntrack`, which the node itself doesn't have:

```bash
# [mac]
kubectl debug node/ebpf-worker --profile=sysadmin --image=nicolaka/netshoot -- sleep 3600 >/dev/null
sleep 5; DBG=$(kubectl get pods -o name | grep node-debugger | tail -1)
kubectl wait --for=condition=Ready $DBG --timeout=200s >/dev/null
kubectl exec frontend -- python3 -c "import urllib.request; urllib.request.urlopen('http://$SVC/', timeout=3)"
CLIENT=$(kubectl get pod client -o jsonpath='{.status.podIP}')
kubectl exec $DBG -- sh -c "conntrack -L 2>/dev/null | wc -l; conntrack -L 2>/dev/null | grep -c -E '$WEB|$CLIENT'; true"
cil cilium-dbg bpf ct list global | grep "$WEB:8080" | grep -m1 'TCP IN' | cut -c1-60
cil cilium-dbg bpf ct list global | grep "$WEB:8080" | grep -m1 'TCP IN' | grep -o 'SourceSecurityID=[0-9]*'
```

```
105
0
TCP IN 10.244.1.212:45706 -> 10.244.1.108:8080 expires=42458
SourceSecurityID=27244
```

The kernel's conntrack table, Act III 02b's ledger, is working: it holds 105 entries, the node's own traffic. None of them has `web`'s or `client`'s address, neither the allowed connection nor the refused one. Cilium tracks Pod connections in its own map, `cilium_ct4_global`, and the entry carries the source's identity: `10.244.1.212` and `27244` are `frontend`'s address and identity from the first table (`expires` is when the entry will be removed). That's the rest of (b): on a Cilium node, `conntrack -L`, `iptables-save` and `nft list ruleset` all come up empty for Pod traffic, and `cilium-dbg` and Hubble are the tools that answer.

### What this cannot settle

- **What was asked.** Hubble's flows here are addresses, ports and TCP flags. Seeing HTTP methods and paths requires a layer 7 (L7, the HTTP layer) policy, which sends that traffic through Cilium's Envoy proxy, an extra hop this course hasn't run. Inside TLS, even that sees nothing (Act XI 06d).
- **Whether the identity is who it claims.** An identity comes from labels. Any Pod in `default` with `app=frontend`, using the same service account, gets `frontend`'s identity and is let in. Who may create such a Pod is RBAC's question (Act IX 06), not the datapath's.

### Tear it down

The `ebpf` cluster goes, with everything on it:

```bash
# [mac]
kubectl delete $DBG >/dev/null
kind delete cluster --name ebpf
rm -f "${TMPDIR:-/tmp}/ebpf.kubeconfig"
cd .. && rm -rf cilium-datapath
```

```
Deleting cluster "ebpf" ...
Deleted nodes: ["ebpf-control-plane" "ebpf-worker"]
```

Then `kind get clusters` should list `netlab`, and no `ebpf`.

> **Check yourself**
>
> 1. What is a security identity, and why did `client` keep its identity when it got a new address?
> 2. What does `web`'s policy map contain after the NetworkPolicy, and why doesn't it list any address?
> 3. A connection is refused on a Cilium node. Which three tools from Acts III and IV show nothing about it, and what do you use instead?
> 4. What did turning Hubble on cost each new connection here, which workloads pay the most, and how far back could it answer?
> 5. Hubble shows a flow from `frontend` was allowed. What can't it tell you about that request, and what would it take to see more?

> **You understand this when you can** read a Pod's security identity and its policy map; find a policy refusal by workload name in Hubble; and say why `iptables`, `nft` and `conntrack` can't explain a Cilium node, and what Hubble's record costs and how long it lasts.

**New words:** security identity · policy map · Hubble flow

**Where you are now:** you can follow a NetworkPolicy decision on a Cilium node from labels to identity to map to a named flow, and you know what that record costs and how little of it is kept.

**Which raises:** Hubble names the workloads but sees only ports and flags. **Can a probe on the node turn the same kernel events into request rates, errors and latency, for an app nobody instrumented?**

---

↑ **[Act XII overview](README.md)** · Prev: **[Cilium's datapath, opened](04-ciliums-datapath-opened.md)** · Next: **[Watching an app without touching it](05-watching-an-app-without-touching-it.md)** →
