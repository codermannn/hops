# Cilium's datapath, opened

Here is the situation. Your platform has grown to a thousand Services. Someone on the platform team has read that kube-proxy "doesn't scale" and wants to replace it with Cilium, and someone else says that's copying what big companies do without a reason. You've been asked for numbers, not opinions: what does a Service cost each connection today, what would it cost with Cilium, and what would you lose?

Act V 04 traced a Service through kube-proxy's `KUBE-SVC` chains, and Act V 04b said Cilium keeps Services "in a map instead". Lesson 03 measured what a drop costs by where it happens. This lesson does the same for a Service.

> **Predict first —** commit to an answer for each.
> **(a)** A client opens a new connection to a Pod's IP address directly, not to any Service. Do the cluster's thousand Services cost that connection anything?
> **(b)** Cilium keeps a Service as an entry in a map. Where in a connection's life does it look the entry up?
> **(c)** You capture the client's traffic with `tcpdump` while it connects to a Service. Which destination address do you see?

### The map: two ways to find a Service

| | kube-proxy (iptables mode) | Cilium, replacing kube-proxy |
|---|---|---|
| a Service is | a rule in `KUBE-SERVICES`, plus chains | an entry in a map |
| looked up | rule by rule, on each new connection's first packet | by its key: where, this lesson finds |
| who writes it | kube-proxy, one Pod per node, watching the API server | the Cilium agent, one Pod per node, watching the API server |
| you read it with | `iptables -t nat -S` | `cilium-dbg service list`, `bpftool` |

### The bench, and kube-proxy by hand

The same `netlab` cluster first, with kube-proxy in its default `iptables` mode. `web` is a Python web server, and `client` will open connections to it; both are pinned to the worker node (`{.items[-1:]}` is the last node) so the connections stay on one node. `web` matters because a Service with a backend is what makes kube-proxy write `KUBE-SVC` chains for it. `conn.py` opens 5,000 new connections, one after another, to a port where nothing listens, so each one is a single packet answered by a reset, and reports the average time per connection. Timing connections straight to the Pod's address, with no Service involved, isolates what the Services cost *everyone*; 5,000 of them, run twice, smooths out the noise. `many.yaml` is a thousand extra Services, all selecting `web`.

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act12.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
mkdir -p cilium-datapath && cd cilium-datapath
cat >| conn.py <<'EOF'
import socket, sys, time
host, port, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
t = time.perf_counter()
for _ in range(n):
    s = socket.socket()
    try: s.connect((host, port))
    except ConnectionRefusedError: pass
    s.close()
print(f"{n} new connections to {host}:{port}, {(time.perf_counter() - t) / n * 1e6:.0f} µs each")
EOF
for i in {1..1000}; do
  printf -- '---\napiVersion: v1\nkind: Service\nmetadata: {name: extra-%d}\nspec: {selector: {app: web}, ports: [{port: 80, targetPort: 8080}]}\n' $i
done >| many.yaml
NODE=$(kubectl get nodes -o jsonpath='{.items[-1:].metadata.name}')
PIN="{\"spec\":{\"nodeName\":\"$NODE\"}}"
kubectl run web --image=python:3.12-slim --labels=app=web --overrides="$PIN" -- python3 -m http.server 8080
kubectl expose pod web --port=80 --target-port=8080
kubectl run client --image=python:3.12-slim --overrides="$PIN" -- sleep 3600
kubectl wait --for=condition=Ready pod/web pod/client --timeout=180s
kubectl cp conn.py client:/conn.py
WEB=$(kubectl get pod web -o jsonpath='{.status.podIP}')
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse.) The `netlab` outputs below came from a run in a namespace called `hops-verify`; yours will say `default`, and addresses and timings will differ.

Count kube-proxy's rules, and time connections straight to `web`'s Pod address, port 9999:

```bash
# [mac]
docker exec $NODE sh -c 'iptables-save | grep -c "^-A KUBE"'
kubectl exec client -- python3 /conn.py $WEB 9999 5000
kubectl exec client -- python3 /conn.py $WEB 9999 5000
```

```
39
5000 new connections to 10.244.1.99:9999, 7 µs each
5000 new connections to 10.244.1.99:9999, 7 µs each
```

39 rules, 7 microseconds a connection. Now add the thousand Services and wait until kube-proxy has written them all:

```bash
# [mac]
kubectl apply -f many.yaml >/dev/null
SECONDS=0
until [ $(docker exec $NODE sh -c 'iptables -t nat -S KUBE-SERVICES | wc -l') -gt 1001 ]; do sleep 1; done
echo "kube-proxy wrote all 1,001 after $SECONDS s"
docker exec $NODE sh -c 'iptables-save | grep -c "^-A KUBE"'
kubectl exec client -- python3 /conn.py $WEB 9999 5000
kubectl exec client -- python3 /conn.py $WEB 9999 5000
```

```
kube-proxy wrote all 1,001 after 45 s
5043
5000 new connections to 10.244.1.99:9999, 14 µs each
5000 new connections to 10.244.1.99:9999, 13 µs each
```

The rules went from 39 to 5,043, about five per Service (Act V 04b's count), and kube-proxy needed 45 seconds to write them all. The loop waits for more than 1,001 lines in `KUBE-SERVICES`, a count that includes the chain's header and the cluster's own Services, so "all 1,001" is when the last of them appeared. Each new connection now takes 13 or 14 microseconds, twice as long, and `client` never used a Service. Look at the chain every new connection starts in:

```bash
# [mac]
docker exec $NODE sh -c 'iptables -t nat -S KUBE-SERVICES | wc -l; iptables -t nat -S KUBE-SERVICES | sed -n 2,3p'
```

```
1007
-A KUBE-SERVICES -d 10.96.165.116/32 -p tcp -m comment --comment "hops-verify/extra-57 cluster IP" -m tcp --dport 80 -j KUBE-SVC-R3CNNUA6Y2EBJOPR
-A KUBE-SERVICES -d 10.96.138.211/32 -p tcp -m comment --comment "hops-verify/extra-754 cluster IP" -m tcp --dport 80 -j KUBE-SVC-UL2UIMP6KTWTCKVS
```

The 1,007 lines are the chain's header, one rule per Service port (the thousand, `web`, `kubernetes` and kube-dns's three ports) and the jump to the NodePort chain. That's why it costs. Every new connection's first packet enters the `nat` table's `PREROUTING`, which jumps to `KUBE-SERVICES`, and the kernel compares the packet with each rule in order: this address and port? No. The next? A connection to a Pod address matches none of them, so it is compared with every one of the thousand before it reaches the end of the chain. That answers (a): yes, every new connection pays for every Service, whether it uses one or not. Only the first packet pays, because conntrack remembers the decision for the rest (Act III 02b).

Clean up `netlab` before the new cluster:

```bash
# [mac]
kubectl delete -f many.yaml >/dev/null
kubectl delete pod/web pod/client service/web
```

### The cluster's way: Cilium without kube-proxy

A second kind cluster, `ebpf`, with no network plugin, as Act X 09's was, and this time no kube-proxy either (`kubeProxyMode: none`). Pods normally reach the API server through the `kubernetes` Service, and with no kube-proxy that Service works only once Cilium is running, so Cilium is told the API server's own address: `ebpf-control-plane`, port 6443. `ipam.mode=kubernetes` has Cilium use the Pod address ranges Kubernetes assigns to each node. This is **kube-proxy replacement**: Cilium doing kube-proxy's whole job. Hubble, Cilium's flow log, is left off for now; lesson 04b turns it on and measures what it costs.

```bash
# [mac]
cat >| kind-ebpf.yaml <<'EOF'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
networking:
  disableDefaultCNI: true
  kubeProxyMode: none
nodes:
  - role: control-plane
  - role: worker
EOF
export EBPFKUBE="${TMPDIR:-/tmp}/ebpf.kubeconfig"
kind create cluster --name ebpf --config kind-ebpf.yaml --kubeconfig "$EBPFKUBE" >/dev/null 2>&1
export KUBECONFIG="$EBPFKUBE"
helm repo add cilium https://helm.cilium.io >/dev/null
helm install cilium cilium/cilium --version 1.19.7 --namespace kube-system \
  --set kubeProxyReplacement=true --set k8sServiceHost=ebpf-control-plane --set k8sServicePort=6443 \
  --set ipam.mode=kubernetes --set hubble.enabled=false >/dev/null
kubectl -n kube-system rollout status ds/cilium --timeout=600s
kubectl get nodes
kubectl -n kube-system get pods -l k8s-app=kube-proxy
```

```
Waiting for daemon set "cilium" rollout to finish: 0 of 2 updated pods are available...
Waiting for daemon set "cilium" rollout to finish: 1 of 2 updated pods are available...
daemon set "cilium" successfully rolled out
NAME                 STATUS   ROLES           AGE     VERSION
ebpf-control-plane   Ready    control-plane   2m27s   v1.37.0
ebpf-worker          Ready    <none>          2m12s   v1.37.0
No resources found in kube-system namespace.
```

No kube-proxy Pod, anywhere. The same two Pods and the same measurement, before and after the thousand Services:

```bash
# [mac]
PIN='{"spec":{"nodeName":"ebpf-worker"}}'
kubectl run web --image=python:3.12-slim --labels=app=web --overrides="$PIN" -- python3 -m http.server 8080 >/dev/null
kubectl expose pod web --port=80 --target-port=8080 >/dev/null
kubectl run client --image=python:3.12-slim --overrides="$PIN" -- sleep 3600 >/dev/null
kubectl wait --for=condition=Ready pod/web pod/client --timeout=300s >/dev/null
kubectl cp conn.py client:/conn.py
WEB=$(kubectl get pod web -o jsonpath='{.status.podIP}')
kubectl exec client -- python3 /conn.py $WEB 9999 5000
kubectl apply -f many.yaml >/dev/null
CIL=$(kubectl -n kube-system get pods -l k8s-app=cilium --field-selector spec.nodeName=ebpf-worker -o name)
SECONDS=0
until [ $(kubectl -n kube-system exec $CIL -c cilium-agent -- cilium-dbg service list | grep -c ClusterIP) -gt 1001 ]; do sleep 1; done
echo "Cilium had all 1,001 in its map after $SECONDS s"
kubectl exec client -- python3 /conn.py $WEB 9999 5000
kubectl exec client -- python3 /conn.py $WEB 9999 5000
docker exec ebpf-worker sh -c 'iptables-save | grep -c KUBE-SVC; true'
```

```
5000 new connections to 10.244.1.146:9999, 8 µs each
Cilium had all 1,001 in its map after 1 s
5000 new connections to 10.244.1.146:9999, 9 µs each
5000 new connections to 10.244.1.146:9999, 9 µs each
0
```

The `0` is the number of lines mentioning `KUBE-SVC` on the node: none (`; true` because `grep -c` exits with an error when it counts nothing). The Cilium agent, one Pod per node from Cilium's DaemonSet, watches the API server for Services and their endpoints, as kube-proxy does, but writes them into a map instead of rules. It had all 1,001 a second after `kubectl apply` returned, where kube-proxy took 45. And a new connection took 8 microseconds with one Service and 9 with 1,001. That's the Cilium half of (a): the Services barely cost a connection that doesn't use them.

### Where the Service went

Ask the Cilium agent on the worker node. `cilium-dbg` is Cilium's own command-line tool, run inside the agent's container (Act V 04b called it `cilium`):

```bash
# [mac]
SVC=$(kubectl get svc web -o jsonpath='{.spec.clusterIP}')
kubectl -n kube-system exec $CIL -c cilium-agent -- cilium-dbg service list | grep -E "^ID|$SVC"
kubectl -n kube-system exec $CIL -c cilium-agent -- cilium-dbg bpf lb list | grep -E "SERVICE|$SVC"
kubectl -n kube-system exec $CIL -c cilium-agent -- cilium-dbg map list | grep -E '^Name|cilium_lb4_(services_v2|backends)'
```

```
ID     Frontend               Service Type   Backend                               
5      10.96.52.89:80/TCP     ClusterIP      1 => 10.244.1.146:8080/TCP (active)   
SERVICE ADDRESS            BACKEND ADDRESS (REVNAT_ID) (SLOT)
10.96.52.89:0/ANY (0)      0.0.0.0:0 (0) (0) [ClusterIP, non-routable]       
10.96.52.89:80/TCP (0)     0.0.0.0:0 (5) (0) [ClusterIP, non-routable]       
10.96.52.89:80/TCP (1)     10.244.1.146:8080/TCP (5) (1)                     
Name                       Num entries   Num errors   Cache enabled
cilium_lb4_services_v2     2174          0            true
cilium_lb4_backends_v3     8             0            true
```

The same Service three ways:

| Command | Reads | Shows |
|---|---|---|
| `cilium-dbg service list` | the agent's memory | the Service's address (its *frontend*) and its backend |
| `cilium-dbg bpf lb list` | the map in the kernel | slot 0 for the Service, slot 1 for its backend, and `(5)`, the Service's ID from the first list |
| `cilium-dbg map list` | the maps' sizes | about two entries per Service, and only 8 backends, because all thousand extra Services share `web`'s one |

The `:0/ANY` and `non-routable` lines are entries that stop the Service's address being used for anything but its own port. Finding a Service is one lookup by its key, address and port, which costs about the same however many entries there are.

### Which programs do the work

Lesson 03 attached a program to an interface. Cilium attaches dozens, and `bpftool` lists them from a node debug Pod:

```bash
# [mac]
kubectl debug node/ebpf-worker --profile=sysadmin --image=nicolaka/netshoot -- sleep 3600 >/dev/null
sleep 5; DBG=$(kubectl get pods -o name | grep node-debugger | tail -1)
kubectl wait --for=condition=Ready $DBG --timeout=200s >/dev/null
kubectl exec $DBG -- apk add -q bpftool
kubectl exec $DBG -- sh -c 'bpftool net show | grep -E "^(xdp|tc):|tcx"'
kubectl exec $DBG -- sh -c 'bpftool cgroup show /sys/fs/cgroup | grep -E "AttachType|connect|getpeername"'
```

```
xdp:
tc:
eth0(11) tcx/ingress cil_from_netdev prog_id 7869 link_id 571 
eth0(11) tcx/egress cil_to_netdev prog_id 7871 link_id 572 
cilium_net(12) tcx/ingress cil_to_host prog_id 7859 link_id 570 
cilium_host(13) tcx/ingress cil_to_host prog_id 7844 link_id 568 
cilium_host(13) tcx/egress cil_from_host prog_id 7847 link_id 569 
lxc_health(15) tcx/ingress cil_from_container prog_id 7883 link_id 573 
cilium_vxlan(16) tcx/ingress cil_from_overlay prog_id 7788 link_id 566 
cilium_vxlan(16) tcx/egress cil_to_overlay prog_id 7785 link_id 567 
lxc97d0839ba926(18) tcx/ingress cil_from_container prog_id 7900 link_id 577 
lxc9c52ab323bf4(20) tcx/ingress cil_from_container prog_id 7907 link_id 578 
ID       AttachType      AttachFlags     Name           
7777     cgroup_inet4_connect multi           cil_sock4_connect                
7775     cgroup_inet6_connect multi           cil_sock6_connect                
7778     cgroup_inet4_getpeername multi           cil_sock4_getpeername                
7781     cgroup_inet6_getpeername multi           cil_sock6_getpeername                
```

No XDP. The interface programs are attached at the **tc hook**: the kernel's traffic-control layer, which runs after the skb is built (lesson 03), in both directions. `tcx` is its newer attachment point. Each Pod's interface (`lxc…`) runs `cil_from_container` on every packet the Pod sends, and the node's `eth0` runs a program each way. The `cilium_` interfaces are Cilium's own: `cilium_host` is the node's side of the Pod network, `cilium_vxlan` the tunnel to the other node (Act IV 04), and `lxc_health` belongs to a Pod Cilium runs to check connectivity.

The Services aren't handled there, though. The second list is programs attached to the node's top-level cgroup, which every container on the node is inside (Act IV 01b). `cil_sock4_connect` runs inside every `connect()` call on the node, before any packet exists. It looks the destination up in the Service map and rewrites it to a backend's address. That's **socket-level load balancing**, and it answers (b): the lookup happens once, in the system call, so no packet ever carries the Service's address.

See it from the client's side:

```bash
# [mac]
IDX=$(kubectl exec client -- cat /sys/class/net/eth0/iflink)
DEV=$(kubectl exec $DBG -- ip -o link | awk -F': ' -v i=$IDX '$1 == i {print $2}' | cut -d@ -f1)
echo "client's interface on the node: $DEV"
kubectl exec $DBG -- timeout 10 tcpdump -nli $DEV -c 1 'tcp[tcpflags] & tcp-syn != 0' 2>/dev/null &
sleep 3
kubectl exec client -- python3 -c "import socket; s = socket.create_connection(('$SVC', 80)); print('the client believes it is connected to', s.getpeername())"
wait
```

```
client's interface on the node: lxc9c52ab323bf4
the client believes it is connected to ('10.96.52.89', 80)
23:45:30.040672 IP 10.244.1.29.45798 > 10.244.1.146.8080: Flags [S], seq 3243276257, win 65430, options [mss 65430,sackOK,TS val 338620999 ecr 0,nop,wscale 10], length 0
```

That answers (c). The client asked for `web`'s Service address, port 80, and `getpeername()` still tells it so, because `cil_sock4_getpeername` rewrites the answer back. On the wire, the SYN went straight to the Pod's own address and port 8080. This is the proof of (b), not just the answer to (c). `tcpdump` on the `lxc` interface takes its copy *before* that interface's tc program runs (lesson 03's map), so a packet that already carries the backend's address was rewritten before it existed, inside `connect()`. With kube-proxy, the same capture would show the Service's address, rewritten later by DNAT in `PREROUTING`. So a capture of a Pod's own connections on a Cilium node shows backends, not Services; map them back with `cilium-dbg service list`.

(`iflink` holds the index of a `veth`'s other end, Act IV 02, which is how the command found `client`'s interface on the node. The `tcpdump` filter keeps only SYNs, `-c 1` stops at the first, and `&`, `sleep 3` and `wait` start the capture before the connection.)

### What this cannot settle

- **Whether to switch.** With a thousand Services, kube-proxy added about six microseconds to each new connection. Whether that matters depends on how many new connections your services open: a few per request is noise, and a proxy that opens one per request might care. kube-proxy's own `nftables` mode, which looks Services up in a map instead of a list (Act V 04b), is the other answer to the same question, and this course hasn't measured it.
- **Everything else Cilium changes.** `iptables -L` no longer explains a node's traffic, lesson 04b finds that `conntrack -L` doesn't either, and what replaces them.

### Tear it down

Keep the `ebpf` cluster: lesson 04b uses it and deletes it. If you stop here instead, `kind delete cluster --name ebpf` removes it. Remove this lesson's Pods and Services (in a new terminal, first `export KUBECONFIG="${TMPDIR:-/tmp}/ebpf.kubeconfig"` and set `DBG` again as in the block that made it):

```bash
# [mac]
kubectl delete -f many.yaml >/dev/null
kubectl delete $DBG pod/web pod/client service/web
kubectl get all
```

```
NAME                 TYPE        CLUSTER-IP   EXTERNAL-IP   PORT(S)   AGE
service/kubernetes   ClusterIP   10.96.0.1    <none>        443/TCP   8m6s
```

> **Check yourself**
>
> 1. Why did a thousand Services slow down connections that didn't use any of them?
> 2. Why does only a connection's first packet pay for the rule walk?
> 3. Where does Cilium keep a Service, and why doesn't the lookup get slower as Services are added?
> 4. Which program translates a Service address to a backend, and at what moment?
> 5. You capture a Pod's traffic on a Cilium node and see no Service addresses at all. Why, and how do you map what you see back to a Service?

> **You understand this when you can** measure what kube-proxy's rule walk costs a new connection and explain why it grows with every Service; read a Service out of Cilium's map; and say where socket-level load balancing does its work and what that changes about reading a capture.

**New words:** kube-proxy replacement · tc hook · socket-level load balancing

**Where you are now:** you can put a number on what Services cost under kube-proxy and under Cilium, find a Service in Cilium's maps, and name the programs that replaced the chains.

**Which raises:** with no `iptables` rules and no kernel conntrack entries to read, a NetworkPolicy drop on this cluster is invisible to every tool from Act IV. **How does Cilium decide who may talk to whom, and how do you see what it refused?**

---

↑ **[Act XII overview](README.md)** · Prev: **[A packet dropped before iptables sees it](03-before-iptables-sees-it.md)** · Next: **[Who may talk, by identity](04b-who-may-talk.md)** →
