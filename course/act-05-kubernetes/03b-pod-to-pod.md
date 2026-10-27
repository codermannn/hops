# Pod to Pod, across nodes

The last lesson ended inside one node: Pods on `netlab-worker` reach each other through the node, by routes. The control-plane node has its own slice of addresses, `10.244.0.0/24`. So a packet from a worker Pod to a `10.244.0.x` Pod has to leave the machine, cross the network between the nodes, and find the right cable on the far side.

Act IV 04 showed one way to do that: VXLAN, which wraps each packet inside a UDP packet between the two machines. Is that what's happening here?

```mermaid
flowchart LR
  subgraph W["node: netlab-worker · 10.244.1.0/24"]
    P1["Pod web"]
  end
  subgraph C["node: netlab-control-plane · 10.244.0.0/24"]
    P2["Pod far"]
  end
  P1 -- "?" --> P2
  classDef here stroke-width:3px;
  class P1,P2 here;
```

*This lesson: the hop between two nodes.*

![Two nodes wiring pods identically, joined by one path between them](../../illustrations/10-containers-and-kubernetes/cni-cross-node.svg)

### One Pod on each node

`web` will land on the worker, as always. For a Pod on the control-plane node, you have to go round the taint from lesson 01b. Naming the node directly with `nodeName` does that: the Pod skips the scheduler, and the taint is a rule for the scheduler. (It's a lab trick. Real clusters leave placement to the scheduler.)

The image is **agnhost**, a small test server from the Kubernetes project. `netexec` makes it answer HTTP on port 8080: `/hostname` returns its Pod name, and `/clientip` returns the address the request came from.

```bash
# [mac]
kubectl create deployment web --image=nginx
kubectl apply -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: far
spec:
  nodeName: netlab-control-plane
  containers:
  - name: agnhost
    image: registry.k8s.io/e2e-test-images/agnhost:2.53
    args: ["netexec", "--http-port=8080"]
EOF
kubectl rollout status deployment web
kubectl wait --for=condition=Ready pod/far      # wait until the Pod reports Ready
kubectl get pods -o wide
```

```
NAME                   READY   STATUS    RESTARTS   AGE   IP            NODE
far                    1/1     Running   0          14s   10.244.0.6    netlab-control-plane
web-7887448d46-4b7cq   1/1     Running   0          15s   10.244.1.60   netlab-worker
```

Different nodes, different slices. From `web`, call `far` (use your `far` IP). The nginx image happens to include `curl`:

```bash
# [mac]
kubectl exec deploy/web -- curl -s http://10.244.0.6:8080/hostname; echo
kubectl exec deploy/web -- curl -s http://10.244.0.6:8080/clientip; echo
```

```
far
10.244.1.60:57982
```

It works, and the second line matters. `far` saw the request come from `10.244.1.60`, which is `web`'s own Pod address. Nothing rewrote it on the way. That is Kubernetes' one rule for Pod networks, and every CNI plugin must keep it: **every Pod can reach every other Pod at its own address, with no NAT in between.** People call this a *flat* network. It matters because `far` can trust what it sees: its logs, and lesson 07's firewall rules, can name the real caller. If the network rewrote addresses on the way, every call from the worker would look like it came from `172.19.0.2`, the node, and no rule could tell `web` from any other Pod there.

### Is there a tunnel?

> **Predict first —** if there were a VXLAN tunnel, as in Act IV 04, what would the packets on the worker's own `eth0` look like as `web` calls `far`?

In Act IV 04, the wire showed only the **outer** packet: node address to node address, inside UDP. A capture filtered on a Pod address saw nothing, because the Pod address was buried inside. So capture on the node's `eth0`, filtered on `far`'s address, and see what turns up.

The node doesn't have `tcpdump`. `kubectl debug node/…` gets you a shell that can see the node's network. It starts a Pod on that node, with your choice of image, in the node's own network namespace (a hostNetwork Pod, from the last lesson). ([Lesson 08d](08d-debug-node.md) shows what else it can and can't see.) Open it in a **second** terminal:

```bash
# [mac] — second terminal
kubectl debug node/netlab-worker -it --image=nicolaka/netshoot
```

It prints `Creating debugging pod node-debugger-netlab-worker-…` and gives you a prompt. Start a capture of packets to or from `far` (use your `far` IP):

```bash
# [pod] — the debug shell, on netlab-worker's network
tcpdump -ni eth0 host 10.244.0.6
```

In your **first** terminal, call `far` again:

```bash
# [mac] — first terminal
kubectl exec deploy/web -- curl -s http://10.244.0.6:8080/hostname; echo
```

The capture prints:

```
IP 10.244.1.60.60066 > 10.244.0.6.8080: Flags [S], seq 521979596, …
IP 10.244.0.6.8080 > 10.244.1.60.60066: Flags [S.], seq 1144694730, ack 521979597, …
IP 10.244.1.60.60066 > 10.244.0.6.8080: Flags [.], ack 1, …
IP 10.244.1.60.60066 > 10.244.0.6.8080: Flags [P.], seq 1:88, … HTTP: GET /hostname HTTP/1.1
IP 10.244.0.6.8080 > 10.244.1.60.60066: Flags [.], ack 88, …
IP 10.244.0.6.8080 > 10.244.1.60.60066: Flags [P.], seq 1:120, … HTTP: HTTP/1.1 200 OK
```

**Pod addresses, bare, on the node's own wire.** The handshake from Act I, then the request and the reply. There's no outer header. To be sure, press Ctrl-C and capture **any** UDP between the two nodes, which would catch VXLAN on either of its usual ports (4789, the standard one from Act IV 04, or 8472, which Linux and Flannel use):

```bash
# [pod]
tcpdump -ni eth0 udp and host 172.19.0.3
```

Call `far` a few more times from your first terminal. The capture stays empty. There is no tunnel. Press Ctrl-C and type `exit`. The debug Pod stays behind after you leave, so delete it:

```bash
# [mac] — first terminal
kubectl get pods                                  # find node-debugger-netlab-worker-…
kubectl delete pod node-debugger-netlab-worker-<suffix>
```

### Then what carries it?

A plain route. Open a node shell in the second terminal and look:

```bash
# [mac] — second terminal
docker exec -it netlab-worker bash
```

```bash
# [node]
ip -br link show type vxlan        # any VXLAN devices?
ip route
```

```
default via 172.19.0.1 dev eth0
10.244.0.0/24 via 172.19.0.3 dev eth0
10.244.1.3 dev veth0461b433 scope host
10.244.1.4 dev veth7615a078 scope host
10.244.1.60 dev vethf5cde8dc scope host
172.19.0.0/16 dev eth0 proto kernel scope link src 172.19.0.2
```

No VXLAN device: the first command printed nothing. (A plain `ip link` also lists `tunl0@NONE`, `gre0@NONE` and similar. Those are empty placeholders the kernel adds to every namespace once its tunnel modules are loaded. All of them are `DOWN`, and nothing uses them.)

The second line is the whole answer: **`10.244.0.0/24 via 172.19.0.3 dev eth0`**. "For any address in the control plane's slice, hand the packet to `172.19.0.3`, the control-plane node, out of `eth0`." It's an ordinary route, the same kind you wrote in Act II. The other node has the mirror image, `10.244.1.0/24 via 172.19.0.2`. The control-plane node receives a packet that isn't addressed to it, and passes it on down `far`'s cable, because both nodes have forwarding switched on (`net.ipv4.ip_forward = 1`, Act IV 02).

<!-- figure: cni-cross-node -->

```
  netlab-worker                                     netlab-control-plane
  Pod web 10.244.1.60                               Pod far 10.244.0.6
    eth0 ─ default via 10.244.1.1                     eth0
     │ veth                                            ▲ veth
     ▼                                                 │
  route: 10.244.0.0/24 via 172.19.0.3      route: 10.244.0.6 dev veth…
     │                                                 ▲
   eth0 172.19.0.2 ──── Docker network 172.19.0.0/16 ──── eth0 172.19.0.3
            the packet on this wire: 10.244.1.60 → 10.244.0.6, unwrapped
```

### Who wrote that route?

You didn't, and lesson 03's plugin only wrote routes for Pods on its own node. Every node has a slice, and it's written on the Node object:

```bash
# [mac]
kubectl get nodes -o custom-columns='NAME:.metadata.name,ADDRESS:.status.addresses[0].address,PODCIDR:.spec.podCIDR'
```

```
NAME                   ADDRESS      PODCIDR
netlab-control-plane   172.19.0.3   10.244.0.0/24
netlab-worker          172.19.0.2   10.244.1.0/24
```

The slice is called the node's **podCIDR**. When a node joins, a controller in **kube-controller-manager**, one of the control-plane Pods from lesson 01, gives it the next free `/24` from the cluster's whole range. Its settings say so:

```bash
# [mac]
kubectl -n kube-system get pod kube-controller-manager-netlab-control-plane -o yaml | grep -E -- '--(allocate-node-cidrs|cluster-cidr)'
```

```
    - --allocate-node-cidrs=true
    - --cluster-cidr=10.244.0.0/16
```
 The kindnet Pod on each node then reads the Node objects and turns these rows into routes: "that node's podCIDR, via that node's address". It also writes the slice into the CNI config from lesson 03, which is how `host-local` knew to hand out `10.244.1.x`.

Now take a route away.

> **Predict first —** you delete `10.244.0.0/24 via 172.19.0.3` on the worker. What happens to `web` → `far`? And does the route stay gone?

```bash
# [node]
ip route del 10.244.0.0/24
ip route get 10.244.0.6             # which way would a packet go now?
```

```
10.244.0.6 via 172.19.0.1 dev eth0 src 172.19.0.2 uid 0
```

With no route for the slice, the packet falls through to the default route, to `172.19.0.1`. That's Docker's gateway, which has never heard of `10.244.0.6` and drops it:

```bash
# [mac]
kubectl exec deploy/web -- curl -s -m 3 http://10.244.0.6:8080/hostname; echo "exit $?"
```

```
command terminated with exit code 28
exit 28
```

`28` is curl's "timed out". Now wait about ten seconds and look again:

```bash
# [node]
sleep 10
ip route | grep 10.244.0.0
```

```
10.244.0.0/24 via 172.19.0.3 dev eth0
```

It's back. kindnet's own log says so:

```bash
# [mac]
kubectl -n kube-system logs -l app=kindnet --since=1m --tail=-1 | grep "Adding route"
```

```
routes.go:62] Adding route {Ifindex: 0 Dst: 10.244.0.0/24 Src: <nil> Gw: 172.19.0.3 …}
```

(`--tail=-1` matters: with `-l`, `kubectl logs` shows only the last 10 lines of each Pod, and kindnet's ten-second "Handling node" lines would push this one out.) kindnet checks every ten seconds or so, compares the node's routes with the Node objects, and fixes the difference. It's the same desired-state idea as lesson 01b, run by a different program.

### Who knows which Pod is where?

Three places hold Pod addresses, and each knows a different amount:

| What | Where | Who knows it |
|---|---|---|
| Each node's slice (`10.244.1.0/24`) | the Node object, `spec.podCIDR`, in the API server | everyone: every node's kindnet reads it |
| Which addresses are taken in a slice | `/run/cni-ipam-state/kindnet/` (lesson 03) | only that node; it never tells the API server |
| Which Pod has which address | the Pod object, `status.podIP` (`kubectl get pods -o wide`), reported by the kubelet from the plugin's result | the API server, and anything that asks it |

The worker knows only "`10.244.0.x` is over there". It doesn't know or need to know which Pod is `10.244.0.6`. Getting the packet to the right machine is enough. That machine has a per-Pod route for the last step.

### When a plain route isn't enough

This works because both nodes sit on one network, Docker's `172.19.0.0/16`, with nothing between them. The worker hands the packet straight to the control-plane node.

Real clusters often have a router between nodes, for example nodes in different subnets of a cloud network. The router has no route for `10.244.0.0/24`, so it does what Docker's gateway did when you deleted the route: it drops the packet. There are three ways out, and CNI plugins differ mainly in which one they pick:

| Way out | How | Examples | Cost |
|---|---|---|---|
| **Wrap it** (a tunnel, or **overlay**) | Put the Pod packet inside another packet addressed node to node. The router only sees node addresses | Flannel: VXLAN, the Pod's frame inside UDP (Act IV 04). Calico's default manifest: **IP-in-IP**, the Pod's IP packet inside a second IP header, through that `tunl0` device | VXLAN adds about 50 bytes per packet, IP-in-IP about 20, so the Pod's MTU must shrink (Act IV 04) |
| **Teach the routers** | Each node tells the routers "`10.244.1.0/24` is at me" using **BGP**, the routers' own protocol ([Act II 02b](../act-02-two-machines/02b-routing-and-bgp.md)) | Calico in BGP mode | you need routers that accept it |
| **Use addresses the network already knows** | Give each Pod a real address from the cloud network itself | AWS VPC CNI on EKS | uses up the network's addresses |

A fourth name you'll hear is **Cilium**. It can wrap or route, like the others. What makes it different only makes sense after Part 3, so [the kube-proxy limits lesson](04b-kube-proxy-limits.md) comes back to it, along with its traffic viewer, Hubble.

Three similar names, and none of them is the others:

| Name | What it is | Where you met it |
|---|---|---|
| **veth** | a virtual cable with two ends, on one machine | Act IV 02, lesson 03 |
| **VLAN** | a tag on Ethernet frames that splits one physical network into several | [Act II 01b](../act-02-two-machines/01b-vlans-and-segmentation.md) |
| **VXLAN** | a tunnel: Ethernet frames wrapped in UDP, sent between machines | Act IV 04 |

<details>
<summary>Later, not now: a second cluster with a different CNI</summary>

**You don't need this yet.** It builds a second cluster with kindnet switched off, so you can install another plugin and compare. Come back after Part 4 if you want to.

```bash
# [mac]
cat > kind-cni.yaml <<'EOF'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
networking:
  disableDefaultCNI: true          # no kindnet: you install the CNI
  podSubnet: "10.244.0.0/16"       # Flannel's default
nodes:
  - role: control-plane
  - role: worker
EOF

kind create cluster --name netcni --config kind-cni.yaml --image kindest/node:v1.36.1
kubectl get nodes                # both NotReady: there is no CNI yet
```

Both nodes stay `NotReady`, and CoreDNS stays `Pending`, until a CNI exists, because a node with no Pod network can't run Pods. Then install one:

```bash
# [mac]
# Flannel: wraps cross-node packets in VXLAN, so udp/8472 is busy. It does NOT enforce NetworkPolicy.
kubectl apply -f https://github.com/flannel-io/flannel/releases/latest/download/kube-flannel.yml
```

For NetworkPolicy enforcement (lesson 07), use Calico instead. Its default Pod range is `192.168.0.0/16`, so change `podSubnet` to that before creating the cluster. Its manifest wraps cross-node packets in IP-in-IP, so look for `tunl0` with a route through it:

```bash
# [mac]
kubectl apply -f https://raw.githubusercontent.com/projectcalico/calico/v3.28.0/manifests/calico.yaml
kubectl -n kube-system rollout status ds/calico-node
```

kind switches `kubectl` to the new cluster. Switch back with `kubectl config use-context kind-netlab`. Delete it with `kind delete cluster --name netcni`.

</details>

**Clean up:**

```bash
# [mac]
kubectl delete deployment web
kubectl delete pod far
```

Type `exit` in the node shell.

> **Check yourself —** you add a third node, and it's given `10.244.2.0/24`. What has to appear on `netlab-worker` before its Pods can reach Pods on the new node, and who puts it there?

<details>
<summary>Answer</summary>

One route: `10.244.2.0/24 via <the new node's address> dev eth0`. kindnet on the worker writes it when it sees the new Node object and its `podCIDR`. Nothing changes for existing Pods, and no Pod-by-Pod information is needed. The new node's own kindnet writes the two routes back, and its `host-local` hands out `10.244.2.x`.

</details>

> **You understand this when you can** show that a Pod on one node reaches a Pod on the other at its own address (`/clientip`), find the one route that makes it work and say who wrote it, show with `tcpdump` that nothing wraps the packet, and predict what happens when that route is deleted and why it comes back. Say what a router between the nodes would break, and name the three ways a CNI plugin gets round it.

**New words:** flat network (no NAT between Pods) · podCIDR · overlay · BGP

**Not in this act:** setting up BGP, and how a cloud CNI assigns addresses. Act X 09 builds a cluster whose Pods *do* travel in a VXLAN tunnel, and captures it.

**Where you are now** — Any Pod can reach any Pod by its address. But lesson 01b showed that a replaced Pod gets a new address, so an address you saved today points at nothing tomorrow. The kubelet reports the new one to the API server, in `status.podIP` (the last row of the table above). In lesson 00 you fixed the same problem with a front door, a `DNAT` rule you rewrote by hand once you'd found the new address yourself. Next you'll write that rule again, inside a node, then watch the cluster read the new addresses from the API server and write it for you.

---

← Prev: **[The node's end of the cable](03a-the-nodes-end-of-the-cable.md)** · ↑ **[Act V overview](README.md)** · Next: **[Services and kube-proxy](04-services.md)** →
