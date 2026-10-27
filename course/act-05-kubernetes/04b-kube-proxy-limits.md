# Where kube-proxy runs out of road — rules, coin flips and what replaces them

**Go deeper (optional).** Skip this on a first pass. Nothing in the core lessons needs it, and you can come back after the act.

The last lesson ended with three Pods behind one Service, and about a dozen rules in each node's `nat` table to make it work. A real cluster has hundreds or thousands of Services, and kube-proxy writes the same shape for every one. This lesson measures what that costs, finds three things the rules can't do at all, and meets the three replacements: nftables, IPVS and eBPF.

```mermaid
flowchart LR
  KP["kube-proxy"] -- "writes" --> T["one rule table per node"]
  T --> Q1["how big?"]
  T --> Q2["how fair?"]
  T --> Q3["what can it see?"]
  classDef here stroke-width:3px;
  class T here;
```

*This lesson: the rule table, under load.*

### Start state

The `api` Deployment (3 replicas), its Service and the `client` Pod from the last lesson. If you cleaned up, make them again:

```bash
# [mac]
kubectl create deployment api --replicas=3 \
  --image=registry.k8s.io/e2e-test-images/agnhost:2.53 -- /agnhost netexec --http-port=8080
kubectl expose deployment api --port=80 --target-port=8080
kubectl run client --image=nicolaka/netshoot -- sleep infinity
kubectl rollout status deployment api
kubectl wait --for=condition=Ready pod/client
```

Save the Service's ClusterIP in a variable on your Mac, since yours will differ from the one shown here:

```bash
# [mac]
IP=$(kubectl get service api -o jsonpath='{.spec.clusterIP}'); echo $IP
```

And a node shell in a second terminal: `docker exec -it netlab-worker bash`.

### How many rules per Service?

> **Predict first —** the cluster has three Services now (`kubernetes`, `kube-dns` and `api`). You add 50 more, each in front of the same 3 Pods. How many more `nat` rules will kube-proxy write?

Count first:

```bash
# [node]
iptables-save -t nat | grep -c '^-A KUBE-'
```

```
45
```

Now add 50 Services. `--name` gives each a different name. They all select the same three Pods:

```bash
# [mac]
for i in $(seq 1 50); do kubectl expose deployment api --name=api-$i --port=80 --target-port=8080; done
```

```bash
# [node]
iptables-save -t nat | grep -c '^-A KUBE-'
iptables-save -t nat | grep -c 'default/api-7[ "]'      # just one of the new Services
```

```
595
11
```

550 more rules, **11 per Service**. Here is the arithmetic, from the chains you read last lesson:

| Rules | Why |
|---|---|
| 1 | its line in `KUBE-SERVICES` |
| 1 | the `KUBE-MARK-MASQ` line at the top of its `KUBE-SVC` |
| 3 | one coin-flip branch per Pod in `KUBE-SVC` |
| 6 | two lines per Pod in each `KUBE-SEP` (mark, then `DNAT`) |

So it's `2 + 3 × Pods` per Service port, and the total grows with Services × Pods. (A Service with several ports gets this set once per port. `kube-dns` has three.) A thousand Services with ten Pods each is about 32,000 rules on every node. kube-proxy reports its own count, on a local port only the node can reach:

```bash
# [node]
curl -s localhost:10249/metrics | grep 'iptables_total.*IPv4.*nat'
```

```
kubeproxy_sync_proxy_rules_iptables_total{ip_family="IPv4",table="nat"} 595
```

### Does every packet walk the list?

`KUBE-SERVICES` now has 56 lines: one for each of the 55 Service ports (`kubernetes` 1, `kube-dns` 3, the 51 `api` Services 1 each), plus a last line, `KUBE-NODEPORTS`, which handles NodePort Services ([Service shapes](05b-service-shapes.md)) and must come last. A chain is a list, read top to bottom until something matches. So the 49th Service is found after 48 comparisons that fail.

But not for every packet. The connection tracker ([Act III 02b](../act-03-the-internet/02b-conntrack.md)) means the `nat` table only sees the **first packet of each connection**. Every later packet already knows its rewrite. You can see that in the counters. Zero them, make three calls, and read them back:

```bash
# [node]
iptables -t nat -Z KUBE-SERVICES          # set this chain's counters to zero
```

```bash
# [mac]
for i in 1 2 3; do kubectl exec client -- curl -s http://$IP/hostname > /dev/null; done
```

```bash
# [node]
iptables -t nat -L KUBE-SERVICES -v -n | grep 'default/api cluster IP'
iptables -t nat -L KUBE-SERVICES -v -n | tail -1
```

```
    3   180 KUBE-SVC-BL4VTDSJDQ5TV32O  tcp  --  *  *  0.0.0.0/0  10.96.81.171  /* default/api cluster IP */ tcp dpt:80
    6   360 KUBE-NODEPORTS  all  --  *  *  0.0.0.0/0  0.0.0.0/0  /* kubernetes service nodeports; … */ ADDRTYPE match dst-type LOCAL
```

Each call was a whole HTTP exchange of about ten packets, yet the `api` line counted **3 packets, 180 bytes**: three SYNs of 60 bytes. A counter counts only the packets that *matched* a rule, and only first packets reach this table. The last line is the interesting one. It catches new connections to the node's own addresses that matched no Service, and every one of those 6 was compared against all 55 lines above it first. That is the walk: per new connection, and longer with every Service you add.

The second cost isn't the packet's, it's kube-proxy's. When any Pod or Service changes, kube-proxy rewrites its rules on every node, and the more rules there are, the longer that takes. Its metrics time it (`kubeproxy_sync_proxy_rules_duration_seconds`). On a large cluster that churns, the symptom isn't slow packets. It's **slow convergence**: a few seconds in which a node's rules still send traffic to a Pod that has gone.

Remove the 50:

```bash
# [mac]
for i in $(seq 1 50); do kubectl delete service api-$i; done
```

### Is a coin flip fair?

![One front address spreading requests over several servers](../../illustrations/06-core-services/load-balancing.svg)

For short requests, yes. Each new connection flips the coins, so each Pod gets a third of them.

> **Predict first —** now the clients open **long-lived** connections instead: a database pool, a gRPC channel, a WebSocket. Each lasts hours. Two clients connect. What's the chance both land on the same Pod, and what do the rules do about it afterwards?

<details>
<summary>Answer</summary>

One in three, and then nothing. The rule has no memory. It doesn't know how many connections a Pod already has, or that this one will last four hours, or that a Pod's node is overloaded. It flips, and conntrack pins the connection to that Pod for its whole life. With a few long-lived connections, "even on average" and "even right now" are very different things. The balancing has **no state to balance with**.

</details>

### What can a rule see?

> **Check yourself —** you want "allow `GET /books`, refuse `POST /books`" for a Service. Can kube-proxy's rules do it?

<details>
<summary>Answer</summary>

No. A `KUBE-SERVICES` rule matches the destination address, protocol and port: fields in the IP and TCP headers. The HTTP method and path are the **payload**, bytes that arrive after the handshake, and often encrypted. The `nat` table decides on the first packet, the SYN, before any of those bytes exist. This blindness is built in: the rules work at layers 3 and 4, and this is a layer 7 question. Answering it takes a program that reads the stream, like the Ingress in lesson 06, a service-mesh proxy, or code in the kernel that can parse.

</details>

So there are three complaints: a list that grows with every Service, balancing with no memory, and no view above layer 4. They share one cause. The decision is made by a general packet filter, configured with rules, looking at two headers.

### Fix 1: nftables mode

**nftables** is the newer packet filter in Linux, the successor to iptables. kube-proxy can write nftables instead (`mode: nftables` in its config, or `kubeProxyMode: nftables` in a kind cluster's config). On a throwaway kind cluster made in that mode for this lesson (its Service was called `web`, with two Pods at `10.244.0.9` and `.10`), each Service is one entry in a **map**, a lookup table, rather than a line in a list:

```
10.96.94.152 . tcp . 80 : goto service-PFISGYVC-default/web/tcp/
```

and the Service's own chain picks a Pod with one map lookup, with no chain per Pod:

```
dnat ip to numgen random mod 2 map { 0 : 10.244.0.10 . 8080, 1 : 10.244.0.9 . 8080 }
```

`numgen random mod 2` picks 0 or 1, and the map turns that number into a Pod address. Finding a Service no longer depends on how many others exist, and `iptables -t nat -S` on such a node shows no `KUBE-SVC` chains at all. (A Service with no Pods still gets a reject, from a map in a filter hook.) This is the direction Kubernetes is moving. It fixes the list. It doesn't fix the coin flip's missing memory, or the layer 7 blindness.

### Fix 2: IPVS mode, the older path

**IPVS** is a load balancer built into the Linux kernel, and kube-proxy has a mode that uses it. It keeps a hash table of virtual addresses instead of a list. Because it's a load balancer, not a filter, it counts connections per Pod and can offer real choices like **least-connections**, which fixes the memoryless coin. On such a node, `ipvsadm -Ln` lists each ClusterIP with its Pods and their connection counts. It also needs every ClusterIP put on a dummy interface, `kube-ipvs0`, because IPVS only handles traffic addressed to the machine itself. Nobody serves anything there; the address is only a prop.

Run a cluster in IPVS mode today and kube-proxy's own log says:

```
"The ipvs proxier is now deprecated and may be removed in a future release. Please use 'nftables' instead."
```

So learn to recognise it, and don't start anything new on it. It still can't see above layer 4.

### Fix 3: eBPF, and Cilium

To fix all three complaints, you'd need **your own program** in the kernel's packet path: one that can keep a map, keep state, read past the TCP header, and know which workload a packet came from. That's **eBPF**: small programs loaded into the kernel and run on each packet. **Cilium** is a CNI plugin that uses it, and it replaces kube-proxy entirely:

- A Service lookup becomes a lookup in an eBPF map, so there's no `KUBE-SERVICES` chain to walk. On a Cilium node, `iptables -t nat -L KUBE-SERVICES` is missing or nearly empty, and `cilium service list` shows the same Services as map entries.
- Because a program can parse, the `GET`/`POST` rule becomes possible.
- Decisions can key on a workload's **identity**, derived from its labels, rather than an IP address that gets reused. Lesson 07 will make the same trade by hand.

And it has a cost worth seeing clearly. Everything you've diagnosed so far, you diagnosed by **reading a rule table**. When the decision lives in a program, that table is empty, and your best tool is gone. Cilium rebuilds the view with `cilium monitor --type drop` (why a packet died, from inside the program) and **Hubble**, which records flows for the whole cluster, labelled by workload instead of by IP. Hubble exists because the visibility had to be rebuilt once the rules went away.

There's no Cilium node in this act. [Act X 09](../act-10-cluster-security/09-encryption-between-pods.md) builds the course's only Cilium cluster, so read the commands above as names to recognise, not steps to run. Nothing here says eBPF is faster on your cluster. You measured rule counts, which first packets reach the table, and what a coin flip can't know. Decide for yourself how much those weigh.

### One limit none of them remove

Every connection through a Service takes one entry in the conntrack table, because that entry is how the reply gets un-rewritten. The table has a ceiling:

```bash
# [node]
cat /proc/sys/net/netfilter/nf_conntrack_max      # the ceiling
cat /proc/sys/net/netfilter/nf_conntrack_count    # how full it is now
```

```
262144
71
```

If a node opens connections faster than old entries expire (a retry storm, a load test, a chatty sidecar), the count reaches the ceiling, and new connections are **dropped**: no error, no reset, nothing any application logs. Act III 02b and Act IV 03d showed that failure. nftables and IPVS use the same tracker, so neither changes this. eBPF datapaths keep their own tables, with their own limits.

**Clean up:**

```bash
# [mac]
kubectl delete service api
kubectl delete deployment api
kubectl delete pod client
```

> **You understand this when you can** count kube-proxy's rules per Service and give the formula, explain why a `nat` counter moves once per connection rather than per packet, and name the three complaints (the growing list, the memoryless coin, layer 4 blindness). Say which complaints nftables, IPVS and eBPF each address, what IPVS's status is now, and what eBPF costs you in visibility.

**New words:** nftables mode · IPVS · eBPF · Cilium · Hubble

**Where you are now** — Back on the core path. `client` reached `api` at its ClusterIP, but nobody wants to type that. In lesson 00 the front door needed a *name* too. Who answers names in a cluster, and how does a Pod know where to ask?

---

← Prev: **[Services and kube-proxy](04-services.md)** · ↑ **[Act V overview](README.md)** · Next: **[CoreDNS — /etc/hosts for the cluster](05-coredns.md)** →
