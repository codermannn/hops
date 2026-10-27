# Service shapes — when a load-balanced VIP is the wrong answer

**Go deeper (optional).** Skip this on a first pass and come back after the act. The core path continues with [Ingress](06-ingress.md).

So far every Service has been the same shape: one ClusterIP, on no interface, whose packets are rewritten to one of N Pods by a coin flip. That ClusterIP is a **VIP** (virtual IP): an address no machine owns, which kube-proxy's rules swap for a real Pod's address. A Service has a few fields that change that shape. Each one answers a question the plain version can't:

| Question | Field | Section |
|---|---|---|
| "I need *that* Pod, not any Pod" | `clusterIP: None` (headless), `hostname`, `subdomain` | 1 |
| "I need the port as well as the address" | named ports, SRV records | 2 |
| "Send the same client to the same Pod" | `sessionAffinity` | 3 |
| "Let traffic in from outside the cluster" | `type: NodePort`, `type: LoadBalancer` | 4 |
| "Keep the caller's real address" | `externalTrafficPolicy` | 5 |
| "The thing I call isn't in the cluster" | `type: ExternalName` | 6 |

```mermaid
flowchart LR
  N["a Service name"] --> A["one VIP (the default)"]
  N --> B["headless: ?"]
  N --> C["ExternalName: ?"]
  classDef here stroke-width:3px;
  class B,C here;
```

*This lesson: the other shapes a Service can take.*

### Start state

Run a database with three members. They're **not interchangeable**: only one accepts writes, and the other two are read-only copies. So a client needs to reach one particular member, and to know all three by name. A coin flip over all three would send two writes in three to a member that refuses them.

agnhost plays the database here, answering HTTP on port 5432 with its own name. `clusterIP: None` makes the Service **headless**, which the next section explains. `hostname` and `subdomain` give each Pod a name of its own. The YAML is written compactly: `{ a: 1, b: 2 }` and `[ … ]` are YAML's one-line forms of the indented maps and lists you've seen, and `---` separates objects in one file:

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: v1
kind: Service
metadata: { name: db }
spec:
  clusterIP: None                    # headless
  selector: { app: db }
  ports: [ { name: pg, port: 5432 } ]
---
apiVersion: v1
kind: Pod
metadata: { name: db-0, labels: { app: db } }
spec:
  hostname: db-0
  subdomain: db
  containers:
    - { name: pg, image: registry.k8s.io/e2e-test-images/agnhost:2.53, args: [ "netexec", "--http-port=5432" ] }
---
apiVersion: v1
kind: Pod
metadata: { name: db-1, labels: { app: db } }
spec:
  hostname: db-1
  subdomain: db
  containers:
    - { name: pg, image: registry.k8s.io/e2e-test-images/agnhost:2.53, args: [ "netexec", "--http-port=5432" ] }
---
apiVersion: v1
kind: Pod
metadata: { name: db-2, labels: { app: db } }
spec:
  hostname: db-2
  subdomain: db
  containers:
    - { name: pg, image: registry.k8s.io/e2e-test-images/agnhost:2.53, args: [ "netexec", "--http-port=5432" ] }
EOF
kubectl wait --for=condition=Ready pod/db-0 pod/db-1 pod/db-2
```

And an ordinary Service to compare with, called `front`, plus a client:

```bash
# [mac]
kubectl create deployment front --image=registry.k8s.io/e2e-test-images/agnhost:2.53 -- /agnhost netexec --http-port=8080
kubectl expose deployment front --port=80 --target-port=8080
kubectl run client --image=nicolaka/netshoot -- sleep infinity
kubectl rollout status deployment front
kubectl wait --for=condition=Ready pod/client
kubectl get services
```

```
NAME         TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)    AGE
db           ClusterIP   None           <none>        5432/TCP   4s
front        ClusterIP   10.96.247.24   <none>        80/TCP     3s
kubernetes   ClusterIP   10.96.0.1      <none>        443/TCP    3d
```

`db` has `CLUSTER-IP None`.

### 1 · Headless: a name for every Pod's address

> **Predict first —** `front` resolves to one address, its ClusterIP. `db` has no ClusterIP. What will `db` resolve to? And what will the node's `nat` table hold for each?

```bash
# [mac]
kubectl exec client -- dig +short front.default.svc.cluster.local
kubectl exec client -- dig +short db.default.svc.cluster.local
```

```
10.96.247.24

10.244.1.72
10.244.1.74
10.244.1.73
```

`front` gives one VIP. `db` gives **every ready Pod's own address**. Now the rules:

```bash
# [mac]
docker exec netlab-worker sh -c "iptables-save -t nat | grep -c 'default/front'"
docker exec netlab-worker sh -c "iptables-save -t nat | grep -c 'default/db'"
```

```
5
0
```

**Not one rule for `db`.** A headless Service never enters the packet path. It's an instruction to CoreDNS and nothing else, and the client talks straight to a Pod address. The choosing has moved from the kernel's coin flip into the client.

Each Pod is also reachable alone, because it set `hostname` and a `subdomain` matching the Service:

```bash
# [mac]
kubectl exec client -- dig +short db-0.db.default.svc.cluster.local
kubectl exec client -- curl -s http://db-1.db:5432/hostname; echo
```

```
10.244.1.72

db-1
```

One address, `db-0`'s, and `db-1` answering by name. That is all "stable per-Pod DNS names" means: each Pod sets `hostname` and `subdomain`, and CoreDNS turns the pair into a name.

You wrote those two fields by hand, once per Pod. Nothing is watching these Pods, so if you deleted `db-1` it would stay gone. In real work a controller does this for you. It is called a **StatefulSet**: you ask for three replicas, and it creates `db-0`, `db-1` and `db-2`, sets the two fields on each, and recreates any that disappears. You are not missing a feature; you have seen what it is made of. ([Act VII 07](../act-07-workloads/07-the-other-workload-kinds.md) starts from exactly these three Pods.)

Two things to carry away:

- **These records exist only for ready Pods.** If `db-1`'s readiness check fails, it disappears from both answers above (and from the SRV answer in the next section), silently. An empty `dig` for a Pod you can see in `kubectl get pods` is a readiness problem dressed up as a DNS problem.
- **The identity that stays put is the name, not the address.** Pod IPs still change on every replacement. `db-1.db` keeps pointing at whichever Pod is `db-1` now.

### 2 · SRV: the port as well as the address

Every lookup so far has asked for an **A record**: a name to an address, nothing else. An **SRV record** answers "where is this *service*?" It carries a port and a target name, plus a priority and a weight for choosing between targets:

```bash
# [mac]
kubectl exec client -- dig +short SRV _pg._tcp.db.default.svc.cluster.local
```

```
0 33 5432 db-1.db.default.svc.cluster.local.
0 33 5432 db-2.db.default.svc.cluster.local.
0 33 5432 db-0.db.default.svc.cluster.local.
```

Priority 0, weight 33 (a third each), port **5432**, and each member's name. The query name `_pg._tcp` comes from the port's **name**, `name: pg` in the Service. That's why naming ports isn't decoration: a client library can find every member and its port with nothing hard-coded.

### 3 · sessionAffinity: same client, same Pod

`front` balances each new connection by coin flip. Scale it to 3 and call it six times:

```bash
# [mac]
kubectl scale deployment front --replicas=3
kubectl rollout status deployment front
kubectl exec client -- sh -c 'for i in 1 2 3 4 5 6; do curl -s http://front/hostname; echo; done'
```

```
front-5f4f8fcc5c-jp7xh
front-5f4f8fcc5c-52qjl
front-5f4f8fcc5c-t5j2c
front-5f4f8fcc5c-52qjl
front-5f4f8fcc5c-jp7xh
front-5f4f8fcc5c-jp7xh
```

If each Pod keeps its own sessions in memory, that's a problem. `sessionAffinity: ClientIP` sends each client address back to the Pod it used last. (`kubectl patch` changes fields on a live object; you used it in lesson 01b.)

```bash
# [mac]
kubectl patch service front -p '{"spec":{"sessionAffinity":"ClientIP"}}'
kubectl exec client -- sh -c 'for i in 1 2 3 4 5 6; do curl -s http://front/hostname; echo; done'
```

```
front-5f4f8fcc5c-t5j2c
front-5f4f8fcc5c-t5j2c
front-5f4f8fcc5c-t5j2c
front-5f4f8fcc5c-t5j2c
front-5f4f8fcc5c-t5j2c
front-5f4f8fcc5c-t5j2c
```

All six to one Pod. How, if a rule has no memory? Read the rules:

```bash
# [mac]
docker exec netlab-worker sh -c "iptables-save -t nat | grep 'default/front' | grep recent"
```

```
-A KUBE-SEP-3WUHBC4N75EQ4I6M … -m recent --set --name KUBE-SEP-3WUHBC4N75EQ4I6M --mask 255.255.255.255 --rsource … -j DNAT --to-destination 10.244.1.77:8080
…
-A KUBE-SVC-DFME4TBX5E6GT2OD … -m recent --rcheck --seconds 10800 --reap --name KUBE-SEP-RIQA75LNP65BGU7E --mask 255.255.255.255 --rsource -j KUBE-SEP-RIQA75LNP65BGU7E
…
```

The **`recent`** module gives a rule a memory. In each `KUBE-SEP` chain, `--set` writes the caller's source address into a list named after that Pod. In `KUBE-SVC`, before any coin flip, `--rcheck --seconds 10800` asks "is this source in that Pod's list from the last three hours?" and, if so, goes straight there.

This isn't conntrack's job. conntrack keeps the packets of *one* connection on one Pod. Affinity sends a *new* connection where the previous one went, so it needs a record that outlives the connection. It keys on **source address**, so every client behind one NAT gateway counts as one client, and a client whose address changes loses its place.

Turn it off again before the next section:

```bash
# [mac]
kubectl patch service front -p '{"spec":{"sessionAffinity":"None"}}'
```

### 4 · NodePort and LoadBalancer: from outside the cluster

A ClusterIP only works where the rules are, inside the cluster. To let something outside in, a **NodePort** Service opens one port, from 30000–32767, on **every node**. A packet to any node's address on that port is rewritten to one of the Service's Pods, wherever it runs.

```bash
# [mac]
kubectl patch service front -p '{"spec":{"type":"NodePort"}}'
kubectl get service front
```

```
NAME    TYPE       CLUSTER-IP     EXTERNAL-IP   PORT(S)        AGE
front   NodePort   10.96.247.24   <none>        80:31006/TCP   35s
```

`80:31006` means "ClusterIP port 80, node port 31006". Your node port will differ, so use yours below. The node addresses (`172.19.0.2` and `.3`) aren't reachable from a Mac's own terminal on Docker Desktop, so play the outside client from one node calling the other. (Calling a node's port from that same node is treated as internal traffic, so it wouldn't show what an outsider gets.) agnhost's `/clientip` shows who the Pod thinks called it:

```bash
# [mac]
docker exec netlab-control-plane curl -s http://172.19.0.2:31006/clientip; echo     # via the worker
docker exec netlab-worker curl -s http://172.19.0.3:31006/clientip; echo            # via the control plane
```

```
10.244.1.1:11453
172.19.0.3:29377
```

Both nodes answer, even though all three Pods are on the worker. The control-plane node forwarded the request across. But look at the callers: neither is the real one. The first came from the control plane, `172.19.0.3`, and the Pod saw `10.244.1.1`. The second came from the worker, `172.19.0.2`, and the Pod saw `172.19.0.3`. Section 5 explains why.

A **LoadBalancer** Service is a NodePort with a cloud's load balancer in front of it. The cloud creates a balancer with a public address and points it at the node port on your nodes. On kind there's no cloud to ask, so `EXTERNAL-IP` stays `<pending>` forever. Both are the last lesson's rewrite, one and two steps further out.

### 5 · externalTrafficPolicy: keep the caller's address

When the control-plane node forwards a request to a Pod on the worker, the reply has to come back through the control-plane node, so that node can undo its rewrite. To make sure of that, it also rewrites the **source** to its own address, `172.19.0.3`: the `KUBE-MARK-MASQ` and `MASQUERADE` rules from lesson 04. With the default policy, kube-proxy marks **every** packet arriving at a node port this way, even when the Pod is on the same node. That's why the first call showed `10.244.1.1`: the worker rewrote the source to its own address on the Pod's cable (lesson 03). Either way, the Pod sees a node as its caller, so its logs are no use for spotting abuse or locating users. That's `externalTrafficPolicy: Cluster`, the default.

`externalTrafficPolicy: Local` only sends traffic to Pods on the node it arrived at. Nothing is forwarded, so nothing needs a source rewrite.

> **Predict first —** with `Local`, every `front` Pod is on the worker. What happens when the worker calls the control-plane node's node port?

```bash
# [mac]
kubectl patch service front -p '{"spec":{"externalTrafficPolicy":"Local"}}'
docker exec netlab-control-plane curl -s http://172.19.0.2:31006/clientip; echo
docker exec netlab-worker curl -sS -m 3 http://172.19.0.3:31006/clientip; echo
```

```
172.19.0.3:52800

curl: (28) Connection timed out after 3005 milliseconds
```

The worker now sees the **real** caller, `172.19.0.3`. And the control-plane node, with no local Pod, gives no answer at all. It doesn't refuse; it drops:

```bash
# [mac]
docker exec netlab-control-plane iptables-save -t filter | grep 'default/front'
```

```
-A KUBE-EXTERNAL-SERVICES -p tcp -m comment --comment "default/front has no local endpoints" -m addrtype --dst-type LOCAL -m tcp --dport 31006 -j DROP
```

Compare lesson 04: a Service with no Pods at all gets `REJECT`, an instant refusal. A `Local` node with no local Pods gets `DROP`, and the caller waits for its timeout. You traded "every node works" for a truthful source address. In production that's fine, because a cloud load balancer health-checks each node and only sends traffic to nodes with a Pod. On a bare cluster, every Pod-less node is a black hole.

### 6 · ExternalName: a name for something outside

Everything so far resolves to something in the cluster. What if the thing you call isn't in it? An **ExternalName** Service is only a DNS alias:

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: v1
kind: Service
metadata: { name: extdb }
spec:
  type: ExternalName
  externalName: example.com
EOF
kubectl get service extdb
kubectl get endpointslices -l kubernetes.io/service-name=extdb
docker exec netlab-worker sh -c "iptables-save -t nat | grep -c 'default/extdb'"
kubectl exec client -- dig +noall +answer extdb.default.svc.cluster.local
```

```
NAME    TYPE           CLUSTER-IP   EXTERNAL-IP   PORT(S)   AGE
extdb   ExternalName   <none>       example.com   <none>    0s

No resources found in default namespace.

0

extdb.default.svc.cluster.local. 30 IN	CNAME	example.com.
example.com.		30	IN	A	172.66.147.243
example.com.		30	IN	A	104.20.23.154
```

No ClusterIP, no EndpointSlice, no rules. CoreDNS answers with a **CNAME**, a record meaning "this name is an alias: go and look up that one instead". The client does, and the cluster is out of the conversation.

There's a trap. Following a CNAME doesn't change the name the client *asked for*. Your code dialled `extdb.default.svc.cluster.local`, so that's the name it sends in TLS's SNI and in the `Host:` header (Act III). The server has never heard of that name:

```bash
# [mac]
kubectl exec client -- curl -sS -m 5 -o /dev/null https://extdb.default.svc.cluster.local/
```

```
curl: (35) TLS connect error: error:0A000410:SSL routines::ssl/tls alert handshake failure
```

The handshake fails. ExternalName is fine for plain protocols, or for a server whose certificate also covers the cluster name. For most HTTPS, it breaks things. And because nothing in the cluster handles these packets, they leave as ordinary traffic to an outside address. Lesson 07b comes back to what that means for policy.

### The shapes, side by side

```
   CHOOSING A BACKEND
   ClusterIP (default)          headless              ExternalName
   name -> 1 VIP                name -> N Pod IPs     name -> CNAME
   iptables: DNAT chains        iptables: nothing     iptables: nothing
   kernel chooses (coin flip)   client chooses        nothing in cluster to choose

   WHAT THE BACKEND SEES AS THE CLIENT
   sessionAffinity: ClientIP    -m recent, 3h        same source -> same Pod
   externalTrafficPolicy
     Cluster   node A -> Pod on node B   SNAT      source IP LOST, every node works
     Local     node A -> Pod on node A   no SNAT   source IP KEPT, Pod-less nodes drop
```

**Clean up:**

```bash
# [mac]
kubectl delete service db front extdb
kubectl delete deployment front
kubectl delete pod db-0 db-1 db-2 client
```

> **Check yourself —** a teammate says "our headless Service isn't load balancing." What have they misunderstood, and what is doing the choosing now?

<details>
<summary>Answer</summary>

A headless Service never balances; that's the point of asking for one. Without a ClusterIP there are no DNAT chains, so nothing in the kernel chooses a Pod. You saw it: zero rules for `db`, five for `front`. The choosing moved into **the client**. DNS handed it every ready Pod's address, and what it does next is up to the client library: take the first and keep it, rotate through them, or connect to all three. And a client that caches the first address and never looks again will keep calling a Pod that has since been replaced.

</details>

> **You understand this when you can** say why a plain ClusterIP in front of three different database members is worse than none, and what `clusterIP: None` removes from both DNS and the rules. Say what an SRV record adds to an A record, how `sessionAffinity` remembers without conntrack, why a NodePort hides the caller's address, and why `externalTrafficPolicy: Local` keeps it but makes a Pod-less node hang.

**New words:** headless Service · SRV record · sessionAffinity · NodePort · externalTrafficPolicy

**Where you are now** — Back on the core path. A NodePort lets outside traffic in, but it's one port per Service, on high numbers no browser uses, and it can't tell two websites on port 443 apart. How does one public address serve many websites?

---

← Prev: **[CoreDNS — /etc/hosts for the cluster](05-coredns.md)** · ↑ **[Act V overview](README.md)** · Next: **[Ingress — the front door](06-ingress.md)** →
