# CoreDNS — /etc/hosts for the cluster

The last lesson gave `api` a stable address, `10.96.81.171`. Stable, but meaningless. It's different in every cluster, and nobody wants to type it into an app's config. In lesson 00 this was job 5: give the front door a **name**. Act II taught the two ways a name becomes an address: a file, `/etc/hosts`, and a server you ask, DNS.

So who answers names in a cluster, and how does each Pod know where to ask? Start with a Pod's own resolver file.

```mermaid
flowchart LR
  C["client Pod"] -- "what is api.shop?" --> DNS["CoreDNS"]
  DNS -- "10.96.210.2" --> C
  C -- "connect" --> SVC["Service api"]
  classDef here stroke-width:3px;
  class DNS here;
```

*This lesson: names for Services.*

![A bare name tried against each entry in a search list until one query resolves](../../illustrations/10-containers-and-kubernetes/coredns-ndots.svg)

### An app in another namespace

This time put the app in its own Kubernetes namespace, a folder called `shop` (lesson 01a), and the client in `default`. Real clusters are often arranged like this, with each team or app in its own namespace:

```bash
# [mac]
kubectl create namespace shop
kubectl -n shop create deployment api \
  --image=registry.k8s.io/e2e-test-images/agnhost:2.53 -- /agnhost netexec --http-port=8080
kubectl -n shop expose deployment api --port=80 --target-port=8080
kubectl run client --image=nicolaka/netshoot -- sleep infinity
kubectl -n shop rollout status deployment api
kubectl wait --for=condition=Ready pod/client
kubectl -n shop get service api
```

```
NAME   TYPE        CLUSTER-IP    EXTERNAL-IP   PORT(S)   AGE
api    ClusterIP   10.96.210.2   <none>        80/TCP    3s
```

### Who is 10.96.0.10?

The kubelet writes every Pod's `/etc/resolv.conf` when it starts the Pod. Read `client`'s:

```bash
# [mac]
kubectl exec client -- cat /etc/resolv.conf
```

<!-- annotate: pod-resolv-conf -->

```
search default.svc.cluster.local svc.cluster.local cluster.local
nameserver 10.96.0.10
options ndots:5
```

*(Almost every Pod gets these three lines. One setting in a Pod's spec makes the kubelet write the node's own file instead, and then the Pod knows nothing about the cluster's names. Ordinary apps almost never want that, and CoreDNS itself is one of the few that does, as you'll see below. Remember the shape of these three lines: the quickest way to spot that bug is to notice they're missing.)*

> **Predict first —** `10.96.0.10` comes from the same range as `api`'s `10.96.210.2`. What kind of object is it, and what would you look for behind it?

```bash
# [mac]
kubectl -n kube-system get service kube-dns
kubectl -n kube-system get endpointslice -l kubernetes.io/service-name=kube-dns
kubectl -n kube-system get pods -l k8s-app=kube-dns -o wide
```

```
NAME       TYPE        CLUSTER-IP   EXTERNAL-IP   PORT(S)                  AGE
kube-dns   ClusterIP   10.96.0.10   <none>        53/UDP,53/TCP,9153/TCP   3d

NAME             ADDRESSTYPE   PORTS        ENDPOINTS               AGE
kube-dns-4mkng   IPv4          53,53,9153   10.244.1.3,10.244.1.4   3d

NAME                      READY   STATUS    RESTARTS   AGE   IP           NODE
coredns-bc9d49fb7-tc7ss   1/1     Running   0          3d    10.244.1.3   netlab-worker
coredns-bc9d49fb7-wcqpr   1/1     Running   0          3d    10.244.1.4   netlab-worker
```

A Service, exactly like `api`. It's called `kube-dns` for historical reasons. Port 53 is DNS's port (Act II), over both UDP and TCP, and 9153 is where CoreDNS reports its own statistics. Behind it are two Pods running **CoreDNS**, a DNS server. They're the `10.244.1.3` and `.4` files you found in the IPAM folder in lesson 03. And kube-proxy has written rules for it like any other Service:

```bash
# [mac]
docker exec netlab-worker iptables-save -t nat | grep 'KUBE-SERVICES.*kube-dns'
```

```
-A KUBE-SERVICES -d 10.96.0.10/32 -p udp -m comment --comment "kube-system/kube-dns:dns cluster IP" -m udp --dport 53 -j KUBE-SVC-TCOU7JCQXEZGVUNU
-A KUBE-SERVICES -d 10.96.0.10/32 -p tcp -m comment --comment "kube-system/kube-dns:metrics cluster IP" -m tcp --dport 9153 -j KUBE-SVC-JD5MR3NA4I4DYORP
-A KUBE-SERVICES -d 10.96.0.10/32 -p tcp -m comment --comment "kube-system/kube-dns:dns-tcp cluster IP" -m tcp --dport 53 -j KUBE-SVC-ERIFXISQEP7F7OF4
```

One line per port, three ports. So the cluster's DNS server is an ordinary app, reached through the last lesson's NAT rules. Every DNS query a Pod makes goes to a ClusterIP first.

But lesson 04 said Kubernetes *picks* a Service's ClusterIP. How can every Pod's file name `10.96.0.10` in advance? Because a Service can also ask for a particular address, in its `spec.clusterIP`. When the cluster was built, kubeadm (lesson 01) created `kube-dns` asking for `10.96.0.10`, and told each node's kubelet to write the same address into every Pod. Here's the kubelet's side, in its config file on the node:

```bash
# [mac]
docker exec netlab-worker grep -A1 -E 'clusterDNS|clusterDomain' /var/lib/kubelet/config.yaml
```

```
clusterDNS:
- 10.96.0.10
clusterDomain: cluster.local
```

### How CoreDNS knows the names

CoreDNS reads its instructions from a file called the **Corefile**, kept in a ConfigMap (an object that holds a config file):

```bash
# [mac]
kubectl -n kube-system get configmap coredns -o jsonpath='{.data.Corefile}'
```

```
.:53 {
    errors
    health {
       lameduck 5s
    }
    ready
    kubernetes cluster.local in-addr.arpa ip6.arpa {
       pods insecure
       fallthrough in-addr.arpa ip6.arpa
       ttl 30
    }
    prometheus :9153
    forward . /etc/resolv.conf {
       max_concurrent 1000
    }
    cache 30 { … }
    loop
    reload
    loadbalance
}
```

Two lines do almost all the work:

- **`kubernetes cluster.local`**: answer every name ending in `cluster.local` from the API server. CoreDNS watches Services, much as kube-proxy watches EndpointSlices, and builds each name as `<service>.<namespace>.svc.cluster.local`. So `api` in `shop` is `api.shop.svc.cluster.local`, and its answer is the ClusterIP. `ttl 30` tells callers to keep an answer for 30 seconds at most.
- **`forward . /etc/resolv.conf`**: pass every other name on to the DNS server in CoreDNS's **own** `/etc/resolv.conf`. That's how a Pod can look up `example.com`.

Wait: CoreDNS runs in Pods, and every Pod's file says `10.96.0.10`. Wouldn't it forward to itself? No, because CoreDNS uses the setting from the note above:

```bash
# [mac]
kubectl -n kube-system get deployment coredns -o jsonpath='{.spec.template.spec.dnsPolicy}{"\n"}'
```

```
Default
```

`dnsPolicy: Default` means "give this Pod the node's own `resolv.conf`", which points at Docker's DNS server. (The name is confusing: `Default` isn't the default. Ordinary Pods get `ClusterFirst`, the three lines above.)

So it's `/etc/hosts` from Act II with two differences: the file writes itself by watching the cluster, and it answers over the network instead of from disk.

### Calling api by its short name

> **Predict first —** from `client`, in `default`, you call `http://api/hostname`. `api` is in `shop`. Does it resolve?

```bash
# [mac]
kubectl exec client -- curl -sS -m 5 http://api/hostname
kubectl exec client -- curl -s http://api.shop/hostname; echo
```

```
curl: (6) Could not resolve host: api (Domain name not found)
command terminated with exit code 6

api-86b79696fd-6tvnm
```

The bare name fails. Add the namespace and it works. The full name was never typed in either case. The **search list** in `resolv.conf` fills it in. `dig`, the DNS tool from Act II, can show each name it tries: `+search` uses the search list, `+showsearch` prints every attempt, and the other options trim the output to the questions and answers:

```bash
# [mac]
kubectl exec client -- dig +search +showsearch +noall +question +answer api.shop
```

```
;api.shop.default.svc.cluster.local. IN	A
;api.shop.svc.cluster.local.	IN	A
api.shop.svc.cluster.local. 30	IN	A	10.96.210.2
```

Lines starting `;` are questions, and the last line is the answer. The resolver tried the first search entry, `default.svc.cluster.local`, and got nothing. It tried the second, `svc.cluster.local`, and that matched: `api.shop.svc.cluster.local` → `10.96.210.2`, the ClusterIP. Now the bare name:

```bash
# [mac]
kubectl exec client -- dig +search +showsearch +noall +question +answer api
```

```
;api.default.svc.cluster.local.	IN	A
;api.svc.cluster.local.		IN	A
;api.cluster.local.		IN	A
;api.				IN	A
```

Four questions, no answers. The first entry is `client`'s **own** namespace, so a bare name only finds Services in the same namespace. `api.svc.cluster.local` would need a namespace called `api`. And `api.` on its own is a name on the internet, which doesn't exist. **Within a namespace, use the bare name. Across namespaces, add the namespace.**

<!-- figure: coredns-ndots -->

```
  client (namespace default) asks for "api"      resolv.conf: search list + ndots:5
       │  "api" has 0 dots (< 5) → try each search entry first:
       ▼
   api.default.svc.cluster.local   ─►  CoreDNS 10.96.0.10  ─►  NXDOMAIN
   api.svc.cluster.local           ─►  CoreDNS             ─►  NXDOMAIN
   api.cluster.local               ─►  CoreDNS             ─►  NXDOMAIN
   api.                            ─►  (as typed)          ─►  NXDOMAIN
       │  name the namespace instead:
       ▼
   api.shop.svc.cluster.local      ─►  CoreDNS             ─►  A 10.96.210.2  (the ClusterIP)
```

### Why ndots:5 costs queries

When does the resolver use the search list at all? That's the third line, **`ndots:5`**: if a name has fewer than 5 dots, try the search list first, and the name as typed last. Service names have few dots, so they get the search list. But so does nearly every internet name.

> **Predict first —** `client` fetches `http://example.com`. That has one dot, fewer than five. How many DNS queries go out before it connects?

Count them. `tcpdump` (Act II) runs in the client in the background (`&`), `curl` runs, and then the capture is stopped (`kill %1`) and printed:

```bash
# [mac]
kubectl exec client -- sh -c 'tcpdump -ni eth0 -l port 53 2>/dev/null > /tmp/q.txt & sleep 1;
  curl -s -o /dev/null -m 5 http://example.com; sleep 1; kill %1; cat /tmp/q.txt'
```

```
IP 10.244.1.71.48038 > 10.96.0.10.53: 27846+ [1au] AAAA? example.com.default.svc.cluster.local. (78)
IP 10.244.1.71.48038 > 10.96.0.10.53: 7620+ [1au] A? example.com.default.svc.cluster.local. (78)
IP 10.96.0.10.53 > 10.244.1.71.48038: 27846 NXDomain*- 0/1/1 (171)
IP 10.96.0.10.53 > 10.244.1.71.48038: 7620 NXDomain*- 0/1/1 (171)
IP 10.244.1.71.48038 > 10.96.0.10.53: 65150+ [1au] AAAA? example.com.svc.cluster.local. (58)
IP 10.244.1.71.48038 > 10.96.0.10.53: 64871+ [1au] A? example.com.svc.cluster.local. (58)
  … two NXDomain replies …
IP 10.244.1.71.48038 > 10.96.0.10.53: 28462+ [1au] AAAA? example.com.cluster.local. (54)
IP 10.244.1.71.48038 > 10.96.0.10.53: 50132+ [1au] A? example.com.cluster.local. (54)
  … two NXDomain replies …
IP 10.244.1.71.48038 > 10.96.0.10.53: 9613+ [1au] AAAA? example.com. (40)
IP 10.244.1.71.48038 > 10.96.0.10.53: 6672+ [1au] A? example.com. (40)
IP 10.96.0.10.53 > 10.244.1.71.48038: 6672 2/0/1 A 104.20.23.154, A 172.66.147.243 (94)
IP 10.96.0.10.53 > 10.244.1.71.48038: 9613 2/0/1 AAAA 2606:4700:10::ac42:93f3, AAAA 2606:4700:10::6814:179a (118)
```

(Times trimmed.) **Eight queries**: four names, each asked twice, once for an IPv4 address (`A?`) and once for IPv6 (`AAAA?`). Six of them were bound to fail. Count the names: **four tried for every one you meant**, and every miss is a real round trip to CoreDNS. Across a busy cluster, that makes CoreDNS a hotspot.

The fix is a trailing dot. `example.com.` means "this is the whole name, don't search":

```bash
# [mac]
kubectl exec client -- sh -c 'tcpdump -ni eth0 -l port 53 2>/dev/null > /tmp/q.txt & sleep 1;
  curl -s -o /dev/null -m 5 http://example.com./; sleep 1; kill %1; grep -c "?" /tmp/q.txt'
```

```
2
```

Two queries, `A` and `AAAA`, and nothing wasted. (A name with five or more dots is tried as typed first, before the search list. A full Service name like `api.shop.svc.cluster.local` has only four dots, so even that one walks the search list first, unless you add the trailing dot.)

### Pods that use the node's DNS

hostNetwork Pods (lesson 03) live in the node's network namespace, and like CoreDNS, any Pod can ask for `dnsPolicy: Default`. Either way, they get the **node's** file, not the three lines above:

```bash
# [mac]
docker exec netlab-worker cat /etc/resolv.conf
```

```
nameserver 192.168.65.254
options ndots:0
```

(Plus some comments from Docker, trimmed.) That's Docker's DNS server, which has never heard of `cluster.local`. A Pod with this file can't resolve **any** Service name. So if a Pod can reach ClusterIPs but no Service name works at all, read its `resolv.conf` first. If only one name fails, check the namespace.

**Clean up:**

```bash
# [mac]
kubectl delete pod client
kubectl delete namespace shop       # deletes everything in it too
```

> **Check yourself —** a Pod in namespace `web` can't resolve `db`, a Service in namespace `data`, yet `curl` to `db`'s ClusterIP works. Name the fix, and the names the resolver tried.

<details>
<summary>Answer</summary>

Use `db.data` (or the full `db.data.svc.cluster.local`). With a bare `db`, the resolver tried `db.web.svc.cluster.local`, `db.svc.cluster.local`, `db.cluster.local` and `db.`, and none exists. The search list starts with the Pod's own namespace, so a bare name only finds Services in that namespace. The ClusterIP works because the NAT rules don't care about names. (Here `curl` would fail with exit 6, "Could not resolve host". If it timed out instead, look at the Pod's `resolv.conf`.)

</details>

> **You understand this when you can** show that `10.96.0.10` is a Service in front of the CoreDNS Pods, read the two Corefile lines that answer cluster names and forward the rest, and predict from `resolv.conf` exactly which names a short name expands to, in order. Explain why a bare name only works in its own namespace, count the queries `ndots:5` causes for an internet name, and say what a trailing dot changes.

**New words:** CoreDNS · Corefile · search list · `ndots`

**Not in this act:** changing the Corefile (custom zones, stub domains), and the `dnsPolicy` and `dnsConfig` fields of a Pod.

**Go deeper (optional):** [Service shapes](05b-service-shapes.md): Services with no ClusterIP that return every Pod's address, names for individual Pods, and the ways in from outside the cluster (NodePort, LoadBalancer).

**Where you are now** — Inside the cluster, everything has a name and a stable address. But all of it is inside: `10.96.x` and `10.244.x` mean nothing to your laptop, or to a customer on the internet. How does a request from outside get in, and how does one public address serve many websites?

---

← Prev: **[Services and kube-proxy](04-services.md)** · ↑ **[Act V overview](README.md)** · Next: **[Ingress — the front door](06-ingress.md)** →
