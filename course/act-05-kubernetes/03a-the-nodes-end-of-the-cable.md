# The node's end of the cable — one address on every veth

You run `ip addr` on a node and see `10.244.1.1/32` on three different interfaces, one per Pod. In any other setting that is a duplicate-address alarm. Here it is the design. [The last lesson](03-cni.md) ran the plugin that builds each Pod's cable and left one of its five items unexplained: the address on the node's end. This lesson shows why it is the same on every cable, why it is `/32`, whether any bridge sits behind the cables, and which Pods skip all this wiring.

### One Pod and its cable, again

Make a Pod to look at, and keep a shell on its node, as in the last lesson:

```bash
# [mac]
kubectl create deployment web --image=nginx
kubectl rollout status deployment web
kubectl get pods -o wide
```

```
NAME                   READY   STATUS    RESTARTS   AGE   IP            NODE
web-7887448d46-4b7cq   1/1     Running   0          2s    10.244.1.60   netlab-worker
```

```bash
# [mac] — second terminal
docker exec -it netlab-worker bash
```

```bash
# [node]
crictl pods --name web --state ready                   # note the POD ID
crictl inspectp <POD-ID> | grep -m1 /netns/            # the pinned file
NS=cni-c6892e42-69ba-3a48-b76d-b4591824c2ee            # yours, from the line above
```

### What address is on the node's end?

The last lesson's list of five things a plugin builds included item 4, an address on the node's end of each cable. You haven't looked at it yet.

> **Predict first —** every Pod on this node sends everything to `10.244.1.1`. Which interface on the node has that address?

```bash
# [node]
ip -4 -o addr show | grep veth
```

```
13: veth0461b433    inet 10.244.1.1/32 scope global veth0461b433
14: veth7615a078    inet 10.244.1.1/32 scope global veth7615a078
70: vethf5cde8dc    inet 10.244.1.1/32 scope global vethf5cde8dc
```

All of them. Every node-side veth has the same address, `10.244.1.1/32`. Is that even allowed? It is. Linux keeps a list of "addresses this machine owns", the **local table**:

```bash
# [node]
ip route show table local | grep 10.244.1.1
```

```
local 10.244.1.1 dev veth0461b433 proto kernel scope host src 10.244.1.1
local 10.244.1.1 dev veth7615a078 proto kernel scope host src 10.244.1.1
local 10.244.1.1 dev vethf5cde8dc proto kernel scope host src 10.244.1.1
```

Each line says the same thing: "a packet for `10.244.1.1` is for *this machine*." So whichever cable a Pod sends down, the node is at the other end, answering as `10.244.1.1`. Three matching lines are harmless, because all three mean the same thing.

**Why `/32` and not `/24`?** Three facts about Linux explain it:

1. An address on an interface means "this address is mine" (the local table above).
2. If the address has a prefix shorter than `/32`, Linux **also** adds a route: "the whole range is out this interface".
3. To send a packet, the node uses the **most specific** route that matches the destination. If two are equally specific, it uses whichever is listed first.

Test all three with two stand-in Pods: two namespaces, each with one cable to the node, its own address and the node as its gateway. This is what the plugin built for `byhand`, done by hand. Nothing here touches the cluster, and you delete it all at the end:

```bash
# [node]
ip netns add p1; ip netns add p2
ip link add t1 type veth peer name eth0 netns p1
ip link add t2 type veth peer name eth0 netns p2
for n in p1 p2; do ip -n $n link set lo up; ip -n $n link set eth0 up; done
ip link set t1 up; ip link set t2 up
ip -n p1 addr add 10.99.0.50/24 dev eth0      # p1 is at the end of t1
ip -n p2 addr add 10.99.0.51/24 dev eth0      # p2 is at the end of t2
for n in p1 p2; do ip -n $n route add 10.99.0.1 dev eth0 scope link; ip -n $n route add default via 10.99.0.1; done
```

The Pods' ends are done. Each has its own exact address. Now the node's ends, as `/24`, and a small helper that tries to reach both Pods. `curl` to a closed port tells you whether the packet arrived: exit **7** means the Pod answered "refused", so it arrived. Exit **28** means a timeout, so it never did:

```bash
# [node]
ip addr add 10.99.0.1/24 dev t1
ip addr add 10.99.0.1/24 dev t2
ip route | grep 10.99
reach() { for ip in 10.99.0.50 10.99.0.51; do curl -s -o /dev/null --connect-timeout 1 http://$ip:9; echo "$ip -> exit $?"; done; }
reach
```

```
10.99.0.0/24 dev t1 proto kernel scope link src 10.99.0.1
10.99.0.0/24 dev t2 proto kernel scope link src 10.99.0.1
10.99.0.50 -> exit 7
10.99.0.51 -> exit 28
```

Fact 2: each cable added its own route for the same range. The two routes tie (fact 3), so the first listed, `t1`, wins every time. `p1`'s packet is right by luck. `p2`'s goes down `t1` too: the node asks "who has `10.99.0.51`?" on that cable only, and `p1` doesn't own it, so nothing answers. **`p2` has the exact address, and it doesn't help.** The node chooses a cable before it learns who is on the other end.

Now add what a CNI adds for each Pod, a route for exactly that address:

```bash
# [node]
ip route add 10.99.0.50/32 dev t1 scope host
ip route add 10.99.0.51/32 dev t2 scope host
ip neigh flush dev t1; ip neigh flush dev t2
reach
```

```
10.99.0.50 -> exit 7
10.99.0.51 -> exit 7
```

Both arrive. An exact route is more specific than either range, so it wins and the tie never matters. Now the node's ends as `/32`, keeping the per-Pod routes:

```bash
# [node]
ip route del 10.99.0.50/32; ip route del 10.99.0.51/32
ip addr flush dev t1; ip addr flush dev t2
ip addr add 10.99.0.1/32 dev t1
ip addr add 10.99.0.1/32 dev t2
ip route add 10.99.0.50/32 dev t1 scope host
ip route add 10.99.0.51/32 dev t2 scope host
ip neigh flush dev t1; ip neigh flush dev t2
ip route | grep 10.99
reach
```

```
10.99.0.50 dev t1 scope host
10.99.0.51 dev t2 scope host
10.99.0.50 -> exit 7
10.99.0.51 -> exit 7
```

The `/32` added no range route (fact 2). Only your two per-Pod routes are listed, and both Pods are reached. Last, take the per-Pod routes away:

```bash
# [node]
ip route del 10.99.0.50/32; ip route del 10.99.0.51/32
reach
```

```
10.99.0.50 -> exit 28
10.99.0.51 -> exit 28
```

Neither arrives, because there's nothing to say which cable leads where. Delete the test:

```bash
# [node]
ip netns del p1; ip netns del p2
```

Deleting a namespace removes the cable in it, and the other end, `t1` or `t2`, goes with it a moment later. `ip -o link show | grep -E ' t[12]'` prints nothing once they're gone.

| Node's end of each cable | Per-Pod routes | `p1` (on `t1`) | `p2` (on `t2`) |
|---|---|---|---|
| `/24` | no | arrives | **doesn't arrive** |
| `/24` | yes | arrives | arrives |
| `/32` | yes | arrives | arrives |
| `/32` | no | doesn't arrive | doesn't arrive |

So the per-Pod routes do the choosing whenever things work, and a Pod's own address can't replace them. The `/32` just leaves out overlapping range routes. It also fails *plainly* when a per-Pod route is missing, with every Pod unreachable. With `/24`, the first Pod works and the rest don't, which looks like a half-working cluster and is harder to debug. And a packet *for* `10.244.1.1` never needs a cable. The node answers it itself:

```bash
# [node]
ip route get 10.244.1.1
```

```
local 10.244.1.1 dev lo src 10.244.1.1
```

Then how does the node pick the right cable for the reply? **Not by the address. By the per-Pod routes** (item 5):

```bash
# [node]
ip route | grep 'scope host'
```

```
10.244.1.3 dev veth0461b433 scope host
10.244.1.4 dev veth7615a078 scope host
10.244.1.60 dev vethf5cde8dc scope host
```

One route per Pod, each naming its cable. A packet for `10.244.1.60` goes down `vethf5cde8dc`, and that cable ends in `web`. And from the Pod's side, when it looks up the Ethernet address for `10.244.1.1` (ARP, Act II), the answer comes from the near end of its **own** cable. Run `ip netns exec $NS ip neigh` and you'll see `10.244.1.1` with that veth's MAC. Every Pod sees a different MAC for the same gateway address. To check which namespace a cable ends in, `ip -o link show` names it:

```bash
# [node]
ip -o link show vethf5cde8dc
```

```
70: vethf5cde8dc@if11: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 65535 … link-netns cni-c6892e42-69ba-3a48-b76d-b4591824c2ee
```

`link-netns` is `web`'s pinned file, `$NS`. (`@if11` is the other end's interface number, `eth0`'s, in that namespace. Every Pod's `eth0` happens to be 11, so it doesn't tell Pods apart.)

### Is there a bridge?

In Act IV 02 you joined namespaces with a bridge, a software switch, and that lesson said every Kubernetes node runs one (`docker0`, `cni0` or similar).

> **Predict first —** is there a bridge on this node?

```bash
# [node]
ip -br link show type bridge
```

It prints nothing. There's no bridge. So how does `web` reach a CoreDNS Pod on the same node? Look again at the Pod's second route: `10.244.1.0/24 via 10.244.1.1`. Even for a neighbour in its own `/24`, the Pod sends to the node. The node looks up its per-Pod routes and sends it down the neighbour's cable. Every packet is **routed** by the node, one hop, rather than **switched** on a shared segment:

| | Act IV: bridge | kindnet: `ptp` |
|---|---|---|
| How Pods connect | every veth plugs into one switch | each veth is its own cable to the node |
| Neighbour to neighbour | switched by MAC address (Layer 2) | routed by the node (Layer 3) |
| The node's address | one, on the bridge | `10.244.1.1` on every cable |
| How the node finds a Pod | the bridge learns MACs | one route per Pod |

So Act IV 02's "every node runs a bridge" is true for many plugins, not all. Both designs work, and plenty of plugins do use a bridge (Flannel's is called `cni0`). kindnet picked routes because they're simpler: there's no switch to keep, and every packet passes through the node's ordinary routing and iptables, which Part 3 relies on.

### Pods with no cable

Not every Pod gets a veth. Look at the IP column for all Pods:

```bash
# [mac]
kubectl get pods -A -o wide
```

Most show a `10.244.` address. A few show `172.19.0.2` or `172.19.0.3`, the **node's own** address: kube-proxy, kindnet, and the control-plane Pods. They ask for `hostNetwork: true`:

Copy this one as is. `{range …}{end}` repeats the part inside for each Pod:

```bash
# [mac]
kubectl get pod -n kube-system -l k8s-app=kube-proxy \
  -o jsonpath='{range .items[*]}{.metadata.name} hostNetwork={.spec.hostNetwork}{"\n"}{end}'
```

```
kube-proxy-d2fbt hostNetwork=true
kube-proxy-qkkct hostNetwork=true
```

A **hostNetwork** Pod gets no namespace of its own and no CNI call. It runs in the node's network namespace, with the node's address. Two reasons:

- These Pods change the **node's** network: kube-proxy writes the node's iptables, kindnet writes the node's routes and CNI config. They have to live where those are.
- The CNI can't wire anything until kindnet has written its config. If kindnet needed a CNI-wired network to start, it would be waiting for itself.

They're the plumbers, and they live in the house.

**Clean up:**

```bash
# [mac]
kubectl delete deployment web
```

Type `exit` in the node shell.

> **Check yourself —** a plugin gives the node's end of every cable `10.244.1.1/24`, and adds no per-Pod routes. You start two Pods on the node. Which one can the node reach, and why?

<details>
<summary>Answer</summary>

Only the Pod on the cable the node lists first. Each `/24` address adds its own route for the whole range, one per cable, and the routes tie, so the first listed wins every time. A packet for the second Pod goes down the first cable, where nobody owns that address and nobody answers the ARP, so it times out. The Pod's exact address does not help, because the node picks a cable before it learns who is on the other end. A per-Pod `/32` route fixes it, which is why the plugin adds one for every Pod.

</details>

> **You understand this when you can** explain how every veth can carry `10.244.1.1` (the local table) and how the node picks a cable (per-Pod routes), say why `/32` rather than `/24`, say why there is no bridge, and pick out the hostNetwork Pods.

**New words:** hostNetwork

**Where you are now** — Pods on the worker reach each other through the node, by routes. But the control-plane node has its own slice, `10.244.0.0/24`, and its own `10.244.0.1` on its cables. A packet from `10.244.1.60` to a `10.244.0.x` Pod has to leave this machine. Over what? Is there a tunnel, like Act IV's VXLAN?

---

← Prev: **[CNI — the veth-pair installer](03-cni.md)** · ↑ **[Act V overview](README.md)** · Next: **[Pod to Pod, across nodes](03b-pod-to-pod.md)** →
