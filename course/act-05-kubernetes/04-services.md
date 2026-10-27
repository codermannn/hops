# Services and kube-proxy — what answers to a ClusterIP?

Lesson 03b ended with every Pod able to reach every other Pod by its address. But lesson 01b showed that a replaced Pod comes back with a **new** address, and Pods are replaced all the time. In lesson 00 you hit the same wall with one app: it came back at `10.0.1.3`, the front door still pointed at `10.0.1.2`, and you fixed it by rewriting a `DNAT` rule by hand.

One thing is different now. In lesson 00 you found the new address yourself. In a cluster it's already written down: the kubelet reports every Pod's address to the API server, as `status.podIP` (lesson 03b's table). Lesson 00 named the program that watches it and rewrites the rule when an address changes: kube-proxy. This lesson writes that front door again, inside a node, then watches kube-proxy write it for you.

```mermaid
flowchart LR
  C["client Pod<br/>(you run curl in it)"] -- "request" --> VIP["a stable address"]
  VIP --> P1["api Pod, copy 1<br/>(web server)"]
  VIP --> P2["api Pod, copy 2<br/>(web server)"]
  KP["kube-proxy, on every node"] -. "writes the rules" .-> VIP
  classDef here stroke-width:3px;
  class VIP,KP here;
```

*This lesson: the stable address in front of changing Pods.*

![Short-lived pods reached through one stable service address](../../illustrations/09-cloud-modern/kubernetes-networking.svg)

### An app, and a client

Two copies of a small test server, and a Pod to call them from. The app is **agnhost** from the last lesson, which answers `/hostname` with its own Pod name, so you can see which copy answered. `--` ends kubectl's options, and what follows is the command to run in the container:

```bash
# [mac]
kubectl create deployment api --replicas=2 \
  --image=registry.k8s.io/e2e-test-images/agnhost:2.53 -- /agnhost netexec --http-port=8080
kubectl run client --image=nicolaka/netshoot -- sleep infinity
kubectl rollout status deployment api
kubectl wait --for=condition=Ready pod/client
kubectl get pods -o wide
```

```
NAME                   READY   STATUS    RESTARTS   AGE   IP            NODE
api-86b79696fd-fs26d   1/1     Running   0          2s    10.244.1.65   netlab-worker
api-86b79696fd-sht2h   1/1     Running   0          2s    10.244.1.66   netlab-worker
client                 1/1     Running   0          2s    10.244.1.67   netlab-worker
```

`client` just sleeps, so it stays up, and you run commands in it with `kubectl exec`. Call one `api` Pod by its address, delete that Pod, and call the same address again:

> **Predict first —** after the delete, the Deployment makes a replacement. Does the old address still answer?

```bash
# [mac]
kubectl exec client -- curl -s http://10.244.1.65:8080/hostname; echo
kubectl delete pod api-86b79696fd-fs26d
kubectl exec client -- curl -s -m 3 http://10.244.1.65:8080/hostname; echo "exit $?"
kubectl get pods -o wide -l app=api
```

```
api-86b79696fd-fs26d
pod "api-86b79696fd-fs26d" deleted from default namespace

command terminated with exit code 28
exit 28

NAME                   READY   STATUS    RESTARTS   AGE   IP            NODE
api-86b79696fd-pww95   1/1     Running   0          3s    10.244.1.68   netlab-worker
api-86b79696fd-sht2h   1/1     Running   0          10s   10.244.1.66   netlab-worker
```

There are two copies again, but the new one is at `.68`. Anything that saved `.65` now times out. This is lesson 00's second break, in a real cluster.

### Be kube-proxy: write the front door yourself

Lesson 00's fix was a `DNAT` rule: packets to a made-up address get their destination rewritten to wherever the app really is. Do it again, on the node. Open a node shell in a second terminal:

```bash
# [mac] — second terminal
docker exec -it netlab-worker bash
```

Pick an address nothing uses, `10.96.99.99`, and try it first:

```bash
# [node]
curl -s -m 3 http://10.96.99.99/hostname; echo "exit $?"
```

```
exit 28
```

Nothing answers. Save your two `api` Pod addresses in variables, so you don't retype them (use yours, from `kubectl get pods -o wide`):

```bash
# [node]
A=10.244.1.66
B=10.244.1.68
```

Now add the rule. It's the lesson 00 rule, in the `OUTPUT` chain, the one that sees packets this machine sends:

```bash
# [node]
iptables -t nat -A OUTPUT -d 10.96.99.99 -p tcp --dport 80 -j DNAT --to-destination $A:8080
curl -s http://10.96.99.99/hostname; echo
```

```
api-86b79696fd-sht2h
```

A made-up address, answered by a real Pod. But one rule only reaches one Pod. You have two, and you'd like them to share the work.

> **Predict first —** iptables reads rules top to bottom and the first match wins. How could you write two rules so that roughly half the connections go to each Pod?

Make the first rule match only half the time. The **statistic** module can do that: `-m statistic --mode random --probability 0.5` makes a rule match on a coin flip. Whatever it doesn't catch falls through to the next rule. Replace your rule with a pair:

```bash
# [node]
iptables -t nat -D OUTPUT -d 10.96.99.99 -p tcp --dport 80 -j DNAT --to-destination $A:8080
iptables -t nat -A OUTPUT -d 10.96.99.99 -p tcp --dport 80 \
  -m statistic --mode random --probability 0.5 -j DNAT --to-destination $A:8080
iptables -t nat -A OUTPUT -d 10.96.99.99 -p tcp --dport 80 -j DNAT --to-destination $B:8080
for i in 1 2 3 4 5 6; do curl -s http://10.96.99.99/hostname; echo; done
```

```
api-86b79696fd-pww95
api-86b79696fd-pww95
api-86b79696fd-sht2h
api-86b79696fd-sht2h
api-86b79696fd-pww95
api-86b79696fd-pww95
```

Both Pods answer, chosen at random for each new connection. You've built a load balancer out of two NAT rules.

> **Predict first —** the same front door, called from the `client` **Pod** instead of from the node. Does it work?

```bash
# [mac]
kubectl exec client -- curl -s -m 3 http://10.96.99.99/hostname; echo "exit $?"
```

```
command terminated with exit code 28
exit 28
```

It times out. The `OUTPUT` chain only sees packets that **this machine** sends. A packet from a Pod arrives up its veth, like a packet from another machine, so it passes through `PREROUTING` instead (Act IV 03), and your rules never see it. You'd need the same rules in `PREROUTING` too. And then you'd need to fix all of them every time an `api` Pod is replaced, on **every node**, because each node rewrites its own packets. That's lesson 00's job 4. Remove yours:

```bash
# [node]
iptables -t nat -D OUTPUT -d 10.96.99.99 -p tcp --dport 80 -j DNAT --to-destination $B:8080
iptables -t nat -D OUTPUT -d 10.96.99.99 -p tcp --dport 80 \
  -m statistic --mode random --probability 0.5 -j DNAT --to-destination $A:8080
```

### Let Kubernetes do it: a Service

Ask for the same front door. `kubectl expose` makes a **Service**: a stable address for a group of Pods. `--port=80` is the port clients use, and `--target-port=8080` is the port the Pods listen on:

```bash
# [mac]
kubectl expose deployment api --port=80 --target-port=8080
kubectl get service api
```

```
NAME   TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)   AGE
api    ClusterIP   10.96.81.171   <none>        80/TCP    0s
```

The address is called the Service's **ClusterIP**. Kubernetes picked it from a range it keeps for Services, `10.96.0.0/16` on kind. Call it from `client` (use your ClusterIP):

```bash
# [mac]
for i in 1 2 3 4 5 6; do kubectl exec client -- curl -s http://10.96.81.171/hostname; echo; done
```

```
api-86b79696fd-pww95
api-86b79696fd-pww95
api-86b79696fd-sht2h
api-86b79696fd-sht2h
api-86b79696fd-sht2h
api-86b79696fd-sht2h
```

Same behaviour as your two rules. Is it the same mechanism?

<!-- figure: k8s-service-path -->

```
  client does:  connect() to 10.96.81.171:80      ← the ClusterIP, on no interface
       │   arrives up its veth → the node's nat table, PREROUTING jumps to:
       ▼
  KUBE-SERVICES        dst 10.96.81.171 dport 80        ──►  KUBE-SVC-BL4V…   (one line per Service port)
       ▼
  KUBE-SVC-BL4V…       probability 0.333 ──► SEP for .66
                       probability 0.500 ──► SEP for .68     (the coin flips)
                       (fall through)    ──► SEP for .69
       ▼
  KUBE-SEP-…           DNAT --to-destination 10.244.1.68:8080      ← the rewrite
       ▼   conntrack records:  10.96.81.171:80  ↔  10.244.1.68:8080
  routed down 10.244.1.68's veth (lesson 03)  →  the Pod calls read()
```

### Read the rules kube-proxy wrote

`iptables-save` prints rules as you typed them, `-A CHAIN …`, one per line. kube-proxy labels each with a comment naming its Service, so `grep` finds them all:

```bash
# [node]
iptables-save -t nat | grep 'default/api'
```

```
-A KUBE-SERVICES -d 10.96.81.171/32 -p tcp -m comment --comment "default/api cluster IP" -m tcp --dport 80 -j KUBE-SVC-BL4VTDSJDQ5TV32O
-A KUBE-SVC-BL4VTDSJDQ5TV32O ! -s 10.244.0.0/16 -d 10.96.81.171/32 … -j KUBE-MARK-MASQ
-A KUBE-SVC-BL4VTDSJDQ5TV32O -m comment --comment "default/api -> 10.244.1.66:8080" -m statistic --mode random --probability 0.50000000000 -j KUBE-SEP-SB2IWSEWLMFQJTHN
-A KUBE-SVC-BL4VTDSJDQ5TV32O -m comment --comment "default/api -> 10.244.1.68:8080" -j KUBE-SEP-GEP3BEQOUTHIWELJ
-A KUBE-SEP-SB2IWSEWLMFQJTHN -s 10.244.1.66/32 … -j KUBE-MARK-MASQ
-A KUBE-SEP-SB2IWSEWLMFQJTHN -p tcp … -j DNAT --to-destination 10.244.1.66:8080
-A KUBE-SEP-GEP3BEQOUTHIWELJ -s 10.244.1.68/32 … -j KUBE-MARK-MASQ
-A KUBE-SEP-GEP3BEQOUTHIWELJ -p tcp … -j DNAT --to-destination 10.244.1.68:8080
```

(Sorted into reading order, and trimmed with `…`.) It's your two rules, spread over three kinds of chain:

| Chain | Holds | Your version |
|---|---|---|
| `KUBE-SERVICES` | one line per Service port: "is this packet for `10.96.81.171:80`? Then go to its chain" | `-d 10.96.99.99 -p tcp --dport 80` |
| `KUBE-SVC-…` | one chain per Service: the coin flips that pick a Pod | `-m statistic … --probability 0.5` |
| `KUBE-SEP-…` | one chain per Pod (**S**ervice **E**nd**P**oint): the rewrite | `-j DNAT --to-destination …` |

So `KUBE-SERVICES` is **one chain**, a list with one line per Service port (a Service with three ports gets three lines). Each line jumps to that Service's own chain. Act IV 03b taught this shape: a jump table, so a packet checks the list and then only one Service's chain. A packet that matches no line, which is most traffic, falls off the end of the list and carries on unchanged.

The `KUBE-MARK-MASQ` lines are extra. They put a mark on packets that come from outside the Pod range, or from a Pod calling itself through its own Service. On the way out, one more chain rewrites the **source** of every marked packet, so the reply comes back the same way:

```bash
# [node]
iptables -t nat -S KUBE-POSTROUTING | grep MASQUERADE
```

```
-A KUBE-POSTROUTING -m comment --comment "kubernetes service traffic requiring SNAT" -j MASQUERADE --random-fully
```

That's Act IV 03's `MASQUERADE`. You'll see it at work in a moment.

Where does `KUBE-SERVICES` get its packets? From both places a packet can start:

```bash
# [node]
iptables -t nat -S PREROUTING | grep KUBE
iptables -t nat -S OUTPUT | grep KUBE
```

```
-A PREROUTING -m comment --comment "kubernetes service portals" -j KUBE-SERVICES
-A OUTPUT -m comment --comment "kubernetes service portals" -j KUBE-SERVICES
```

`OUTPUT` catches packets this node sends itself, like your `curl`. A Pod's packet arrives up its veth, so `PREROUTING` caught `client`'s request. You only hooked `OUTPUT`, so your rules worked from the node but not from a Pod. kube-proxy hooks both.

### Where is 10.96.81.171?

> **Predict first —** something answered at `10.96.81.171`. Which interface on the node has that address?

```bash
# [node]
ip addr | grep 10.96.81.171; echo "matches: $?"
ip route get 10.96.81.171
```

```
matches: 1
10.96.81.171 via 172.19.0.1 dev eth0 src 172.19.0.2 uid 0
```

None. (`grep` exits 1 when it finds nothing.) As far as routing is concerned, `10.96.81.171` is some address out on the internet, to be sent to Docker's gateway. It never gets that far, because the `nat` rules rewrite the destination before the routing decision. A ClusterIP isn't a place. It's a **pattern the rules match**. That's why you can't ping one, and why it works from every node: each node has its own copy of the rules.

The reply needs undoing too: `api` answers from `10.244.1.68`, but `client` called `10.96.81.171`. The connection tracker from [Act III 02b](../act-03-the-internet/02b-conntrack.md) remembers each rewrite and reverses it on the reply. Make one call from the node and look:

```bash
# [node]
curl -s http://10.96.81.171/hostname; echo
conntrack -L -d 10.96.81.171 2>/dev/null | grep 172.19.0.2
```

```
api-86b79696fd-pww95
tcp  6 119 TIME_WAIT src=172.19.0.2 dst=10.96.81.171 sport=56014 dport=80 src=10.244.1.68 dst=10.244.1.1 sport=8080 dport=63070 [ASSURED] …
```

Read it in two halves. The first `src=… dst=…` is the connection as the caller sent it: from the node, to the ClusterIP. The second is the reply conntrack expects: from the Pod `10.244.1.68`. Each reply packet that matches the second half is rewritten to look like the first half. The second half also shows the node's own source was rewritten, to `10.244.1.1`, the address on every veth from lesson 03. That's the `MASQUERADE` above: the call came from the node, outside the Pod range, so it was marked. (Without the `grep` you may also see recent calls from `client`, `src=10.244.1.67`. Entries last about two minutes after a connection closes.)

One Service exists in every cluster from the start: `kubernetes`, at `10.96.0.1`, in front of the API server itself. It works the same way:

```bash
# [mac]
kubectl get service kubernetes
kubectl exec client -- curl -sk https://10.96.0.1/healthz; echo
```

```
NAME         TYPE        CLUSTER-IP   EXTERNAL-IP   PORT(S)   AGE
kubernetes   ClusterIP   10.96.0.1    <none>        443/TCP   3d

ok
```

`-k` skips checking the certificate (the API server's comes from the cluster's own authority, which `client` doesn't know). `/healthz` is the API server's "are you alive?" page. The Service listens on 443, while lesson 01a found the API server on 6443. That's `--port` and `--target-port` again:

```bash
# [mac]
kubectl get endpointslice -l kubernetes.io/service-name=kubernetes
```

```
NAME         ADDRESSTYPE   PORTS   ENDPOINTS    AGE
kubernetes   IPv4          6443    172.19.0.3   3d
```

Port 443 on the ClusterIP, rewritten to port 6443 on the control-plane node. So a Pod finds the API server the way it finds anything else, through a Service.

### Where kube-proxy gets the list of Pods

You never told the Service which Pods to use. Your hand-made rules had the addresses typed in. Where did kube-proxy get them, and how will it hear about new ones?

A Service holds a **selector**: a set of labels (lesson 01b) that its Pods must carry. `expose` copied the Deployment's, `app=api`:

```bash
# [mac]
kubectl get service api -o jsonpath='{.spec.selector}{"\n"}'
kubectl get pods -l app=api --show-labels
kubectl get endpointslice -l kubernetes.io/service-name=api
```

```
{"app":"api"}

NAME                   READY   STATUS    RESTARTS   AGE   LABELS
api-86b79696fd-pww95   1/1     Running   0          37s   app=api,pod-template-hash=86b79696fd
api-86b79696fd-sht2h   1/1     Running   0          44s   app=api,pod-template-hash=86b79696fd

NAME        ADDRESSTYPE   PORTS   ENDPOINTS                 AGE
api-fld55   IPv4          8080    10.244.1.66,10.244.1.68   16s
```

The last object is the link in the middle. A controller in the control plane watches for Pods matching each Service's selector and writes their addresses into an **EndpointSlice**. kube-proxy, on every node, watches EndpointSlices and rewrites its rules when one changes:

```
Service selector app=api ──► controller finds matching, ready Pods ──► EndpointSlice: .66, .68
                                                                            │ watched by
                                                                            ▼
                                                    kube-proxy on each node: one KUBE-SEP per address
```

> **Predict first —** you scale `api` to 3. What happens to the `0.5` in the `KUBE-SVC-…` chain?

```bash
# [mac]
kubectl scale deployment api --replicas=3
kubectl rollout status deployment api
kubectl get endpointslice -l kubernetes.io/service-name=api
```

```
NAME        ADDRESSTYPE   PORTS   ENDPOINTS                             AGE
api-fld55   IPv4          8080    10.244.1.66,10.244.1.68,10.244.1.69   20s
```

```bash
# [node]
iptables -t nat -S KUBE-SVC-BL4VTDSJDQ5TV32O | grep -- '-j KUBE-SEP'     # use your chain name
```

```
-A KUBE-SVC-BL4VTDSJDQ5TV32O -m comment --comment "default/api -> 10.244.1.66:8080" -m statistic --mode random --probability 0.33333333349 -j KUBE-SEP-SB2IWSEWLMFQJTHN
-A KUBE-SVC-BL4VTDSJDQ5TV32O -m comment --comment "default/api -> 10.244.1.68:8080" -m statistic --mode random --probability 0.50000000000 -j KUBE-SEP-GEP3BEQOUTHIWELJ
-A KUBE-SVC-BL4VTDSJDQ5TV32O -m comment --comment "default/api -> 10.244.1.69:8080" -j KUBE-SEP-2V6TZ4437SSU62RG
```

Three branches: one-third, then half of what's left, then the rest. Each Pod gets a third. kube-proxy rewrote the chain within a few seconds, and you didn't touch the node.

The controller adds a Pod to the EndpointSlice only when it is **ready**. A Pod can be `Running` and still not ready, if its readiness check is failing ([Act VII 03](../act-07-workloads/03-probes.md) teaches those checks). A not-ready Pod is held out of every Service, while it keeps running.

### A Service with no Pods

So a Service can end up with nobody behind it. Two common reasons: the selector matches no Pod's labels, or the matching Pods aren't ready. Make the first happen with a typo:

```bash
# [mac]
kubectl patch service api -p '{"spec":{"selector":{"app":"apii"}}}'
kubectl get endpointslice -l kubernetes.io/service-name=api
```

```
NAME        ADDRESSTYPE   PORTS     ENDPOINTS   AGE
api-fld55   IPv4          <unset>   <unset>     29s
```

> **Predict first —** kube-proxy has no Pod to send `10.96.81.171` to. What does the client see: a timeout, like the dead Pod IP, or something else?

```bash
# [mac]
kubectl exec client -- curl -sS -m 3 http://10.96.81.171/
```

```
curl: (7) Failed to connect to 10.96.81.171:80 after 0 ms: Could not connect to server
command terminated with exit code 7
```

**After 0 ms.** Not a timeout: a refusal. The `nat` rules for `default/api` are gone. kube-proxy has written one rule in a different table, **filter**, the table that decides whether packets may pass (Act IV 03). It's in a chain that is *also* called `KUBE-SERVICES`. Tables have separate chains, so this is a second, different chain that happens to share the name. Filter has no `PREROUTING`, so it's hooked from filter's own chains:

```bash
# [node]
iptables -t filter -S | grep -- '-j KUBE-SERVICES'
iptables -t filter -S KUBE-SERVICES | grep default/api
```

```
-A FORWARD -m conntrack --ctstate NEW -m comment --comment "kubernetes service portals" -j KUBE-SERVICES
-A OUTPUT -m conntrack --ctstate NEW -m comment --comment "kubernetes service portals" -j KUBE-SERVICES

-A KUBE-SERVICES -d 10.96.81.171/32 -p tcp -m comment --comment "default/api has no endpoints" -m tcp --dport 80 -j REJECT --reject-with icmp-port-unreachable
```

`FORWARD` sees `client`'s packet, which is passing through the node, and `OUTPUT` sees the node's own. Both send new connections through the filter `KUBE-SERVICES`, where a Service with no Pods gets refused.

`REJECT` throws the packet away **and** sends back an error, so the caller learns at once. (`DROP`, from Act IV, would say nothing, and the caller would wait for its timeout.) So the speed of the failure is a clue. **Instant refusal from a ClusterIP: look at the EndpointSlice.** A timeout means the packet went somewhere and got no answer. Fix the typo:

```bash
# [mac]
kubectl patch service api -p '{"spec":{"selector":{"app":"api"}}}'
kubectl exec client -- curl -s http://10.96.81.171/hostname; echo
```

```
api-86b79696fd-ssgfl
```

(`ssgfl` is the third Pod, from the scale-up.)

### kube-proxy is on every node

```bash
# [mac]
kubectl -n kube-system get pods -l k8s-app=kube-proxy -o wide
```

```
NAME               READY   STATUS    RESTARTS   AGE   IP           NODE
kube-proxy-d2fbt   1/1     Running   0          3d    172.19.0.3   netlab-control-plane
kube-proxy-qkkct   1/1     Running   0          3d    172.19.0.2   netlab-worker
```

One per node (a DaemonSet, from lesson 01), each a hostNetwork Pod (lesson 03), because it writes its own node's iptables. Both nodes hold the same `default/api` rules, so a client on either node reaches the Service. kube-proxy never touches a packet itself. It only writes rules, and the kernel does the rewriting. (The name is older than that: the first kube-proxy really was a proxy program that copied bytes.)

**Clean up:**

```bash
# [mac]
kubectl delete service api
kubectl delete deployment api
kubectl delete pod client
```

Type `exit` in the node shell.

> **Check yourself —** a Service's ClusterIP is `10.96.20.5`. You run `ip addr` on every node and find it nowhere, yet `curl 10.96.20.5` works from any Pod. Where is that address, really? And what would `curl` show if every Pod behind it were deleted?

<details>
<summary>Answer</summary>

It's in the rules. `KUBE-SERVICES` in each node's `nat` table matches packets for `10.96.20.5`, and the Service's `KUBE-SVC`/`KUBE-SEP` chains rewrite them to a real Pod address before routing. conntrack reverses the rewrite on the reply. With no Pods, the EndpointSlice empties, the `nat` rules go, and kube-proxy adds a `REJECT` in the **filter** table, so `curl` fails instantly with exit 7 ("Could not connect to server") rather than timing out.

</details>

> **You understand this when you can** write a two-Pod front door by hand with `DNAT` and `statistic`, then find kube-proxy's version with `iptables-save | grep`, naming what `KUBE-SERVICES`, `KUBE-SVC` and `KUBE-SEP` each hold. Show that a ClusterIP is on no interface, read a conntrack entry for one, trace selector → EndpointSlice → rules, and tell an empty Service (instant `REJECT`) from a dead Pod IP (timeout).

**New words:** Service · ClusterIP · kube-proxy · selector · EndpointSlice

**Not in this act:** readiness checks ([Act VII 03](../act-07-workloads/03-probes.md)). Other Service types, NodePort and LoadBalancer among them, are in [Service shapes](05b-service-shapes.md).

**Go deeper (optional):** [Where kube-proxy runs out of road](04b-kube-proxy-limits.md): what happens to these rules at thousands of Services, and what IPVS, nftables and eBPF change.

**Where you are now** — `client` reached `api` at `10.96.81.171`. But who wants to type that? In lesson 00 the front door needed a *name* too, job 5. Who answers names in a cluster, and how does a Pod know where to ask?

---

← Prev: **[Pod to Pod, across nodes](03b-pod-to-pod.md)** · ↑ **[Act V overview](README.md)** · Next: **[CoreDNS — /etc/hosts for the cluster](05-coredns.md)** →
