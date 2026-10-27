# The Pod — one network namespace, shared

The last lesson ended on something odd. You killed nginx inside a Pod, and for a moment nothing of yours was running in it, yet when nginx came back the Pod still had `10.244.1.22`.

Two earlier lessons give two different explanations for that:

- **Act IV 01** said a namespace exists only while something is in it, and promised "a process on every node whose entire job" is holding Pods' namespaces open.
- **Lesson 00** showed another way: `ip netns add` left a file at `/var/run/netns/app1` that **pinned** the namespace, so it stayed with nobody inside.

So which is it for a Pod: a process, a pinned file, or both? And if a process, what is it?

```mermaid
flowchart LR
  subgraph N["node: netlab-worker"]
    subgraph P["Pod"]
      C1["program"]
      C2["program"]
    end
  end
  classDef here stroke-width:3px;
  class P here;
```

*This lesson: inside one Pod.*

![Several containers inside one pod sharing a single network namespace](../../illustrations/10-containers-and-kubernetes/pod-networking.svg)

### Make a Pod to look at

```bash
# [mac]
kubectl create deployment web --image=nginx
kubectl rollout status deployment web     # waits until it's running
kubectl get pods -o wide
```

```
NAME                   READY   STATUS    RESTARTS   AGE   IP            NODE
web-7887448d46-2pmll   1/1     Running   0          3s    10.244.1.38   netlab-worker
```

Your name and IP will differ. The **NODE** column says which node to open. Open a shell there in a second terminal, and keep it for the rest of the lesson:

```bash
# [mac] — second terminal
docker exec -it netlab-worker bash
```

### Is there a pinned file?

Ask containerd about the `web` Pod. `crictl pods` lists the Pods on this node with a **POD ID**. `crictl inspectp` ("inspect **p**od") prints everything containerd knows about one, which is a lot, so `grep -m1 /netns/` keeps only the first line mentioning a namespace file:

```bash
# [node]
crictl pods --name web --state ready                 # note the POD ID
crictl inspectp <POD-ID> | grep -m1 /netns/          # the first few characters of the ID are enough
```

```
POD ID          CREATED         STATE   NAME                   NAMESPACE
eedc52e3f75bf   2 seconds ago   Ready   web-7887448d46-2pmll   default

          "Sandbox": "/var/run/netns/cni-f84d4822-d173-fc4f-6d49-c2887e0b6e75",
```

There is one, just like `app1`'s, in the same folder. ("Sandbox" is containerd's word for a Pod's setup. The `cni-` prefix is only containerd's naming. The CNI plugin is handed this file later, in the next lesson.) `ip netns list` shows one such file for every Pod on this node that has its own IP. Save the name, so you don't have to paste it again:

```bash
# [node]
NS=cni-f84d4822-d173-fc4f-6d49-c2887e0b6e75      # yours, from the line above
```

So containerd pins every Pod's namespace with a file. That alone explains how it survives a crash. But is anything else living in it?

### Is anything else living in it?

`ip netns pids` lists every process inside a namespace, and `ps -o pid=,comm= -p <pid>` prints one process's PID and name.

> **Predict first —** the Pod has one container, nginx. What processes will you find in its namespace?

```bash
# [node]
# for each PID in the namespace, print its PID and name:
for p in $(ip netns pids $NS); do ps -o pid=,comm= -p $p; done
```

```
  40458 pause
  40484 nginx
  40523 nginx
  …
```

nginx (it runs several worker processes), and **one you didn't ask for: `pause`**. Now stop the nginx container, as if it had crashed, and look again straight away. `crictl ps --pod <POD-ID>` lists that Pod's containers, `-q` prints only their IDs, and `$( … )` drops that ID into the command around it:

```bash
# [node]
crictl stop $(crictl ps --pod <POD-ID> -q)
for p in $(ip netns pids $NS); do ps -o pid=,comm= -p $p; done
```

```
  40458 pause
```

**Only `pause` is left.** Wait about 15 seconds, then look a third time:

```bash
# [node]
for p in $(ip netns pids $NS); do ps -o pid=,comm= -p $p; done
```

```
  40458 pause
  40727 nginx
  …
```

The kubelet started a new nginx (PID `40727`) in the same namespace, and `pause` still has the same PID. On your Mac, `kubectl get pods` shows `RESTARTS 1` and the same IP. `pause`'s program does nothing at all: it sleeps forever. Every Pod has one.

So the answer to "a process or a file?" is **both**. With older runtimes like Docker's, `pause` alone held the network namespace open: that's the process Act IV 01 promised. containerd also pins it with a file. So why keep `pause`?

### Why keep pause, if the namespace is pinned?

> **Predict first —** you compare the namespace files (`/proc/<pid>/ns/…`) of `pause` and the new nginx. Will they all match?

```bash
# [node]
ls -la /proc/40458/ns/net /proc/40727/ns/net      # pause, nginx (use your two PIDs)
ls -la /proc/40458/ns/uts /proc/40727/ns/uts
ls -la /proc/40458/ns/mnt /proc/40727/ns/mnt
```

```
/proc/40458/ns/net -> net:[4026533832]
/proc/40727/ns/net -> net:[4026533832]      same
/proc/40458/ns/uts -> uts:[4026533963]
/proc/40727/ns/uts -> uts:[4026533963]      same
/proc/40458/ns/mnt -> mnt:[4026533962]
/proc/40727/ns/mnt -> mnt:[4026533966]      different
```

Two match and one doesn't. Act IV 01 mentioned there are several kinds of namespace. These three:

| Namespace | Holds | Shared in a Pod? |
|---|---|---|
| `net` | interfaces, IP, routes, ports | **yes**: one IP for the Pod |
| `uts` | the hostname | **yes**: every container sees the Pod's name |
| `mnt` | the files a program sees | no: each container keeps its own image's files |

(A fourth, `ipc`, short for *inter-process communication*, lets programs share memory. It's shared too.) Check the hostname, on your Mac:

```bash
# [mac]
kubectl exec deploy/web -- hostname       # deploy/web means "a Pod of the Deployment web"
```

```
web-7887448d46-2pmll
```

**A Pod shares more than its network.** Only the network namespace has a pinned file. The hostname and `ipc` namespaces exist because `pause` lives in them. And containerd tells every new container to join *pause's* namespaces. `crictl inspect` (no `p`: a container, not a Pod) shows where nginx was told to go:

```bash
# [node]
crictl inspect $(crictl ps --pod <POD-ID> -q) | grep '"path": "/proc'
```

```
"path": "/proc/40458/ns/ipc",
"path": "/proc/40458/ns/uts",
"path": "/proc/40458/ns/net",
```

`/proc/40458/ns/net` is the same namespace the pinned file holds: two handles on one namespace. So:

1. **containerd pins the network namespace** with a file, and the CNI plugin wires it (the next lesson).
2. **`pause` is the Pod's one permanent member.** It never restarts, it holds the shared hostname and `ipc` namespaces, and every container joins *its* namespaces. Containers can crash and come back around it, and the Pod keeps its IP and its name.

<details>
<summary>Aside: why <code>pidof pause</code> shows more pauses than <code>ip netns list</code> shows files</summary>

Run both on the control-plane node. `pidof pause` prints the PID of every process called `pause`:

```bash
# [mac]
docker exec netlab-control-plane pidof pause
docker exec netlab-control-plane ip netns list
```

```
1399 1375 1352 921 918 449 441 433 427

cni-7497a005-d86b-0f77-d873-2274d1772b29 (id: 3)
cni-276b5fc4-6255-3a4f-636c-e9bf48d080e1 (id: 1)
cni-2d332678-8513-5644-7321-ea4e78261f7b (id: 2)
```

Nine pauses, one per Pod, but only three namespace files. Every Pod gets a pause, including Pods that use the **node's own network** instead of a namespace of their own: kube-proxy, kindnet and the control-plane Pods (the CNI lesson explains why). Their pauses sit in the node's network namespace, so they have no `cni-…` file.

</details>

### What sharing a namespace means for programs

Why put several programs in one Pod at all? Real applications often come as a small group that must act as one. A web server plus a **sidecar**, a helper program that runs next to it (say, one that ships its logs). Or an app plus a proxy that handles its TLS. You want separate programs, with separate images and restarts, but *one network identity*: one IP and one `localhost`, so the proxy reaches the app at `127.0.0.1`.

Sharing a network namespace gives you exactly that. It also means sharing everything else in it.

> **Predict first —** put two nginx containers in one Pod. Both try to listen on port 80. What happens to the second one?

`kubectl apply -f -` reads an object's description from the lines that follow, up to `EOF`. In the description, `kind: Pod` says what to make, `metadata.name` names it, and `spec.containers` lists what runs in it:

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: clash
spec:
  containers:
  - name: first
    image: nginx
  - name: second
    image: nginx
EOF
```

Wait about 20 seconds, then look:

```bash
# [mac]
kubectl get pod clash
kubectl logs clash -c second      # -c picks which container's output to show
```

```
NAME    READY   STATUS   RESTARTS      AGE
clash   1/2     Error    1 (19s ago)   25s

nginx: [emerg] bind() to 0.0.0.0:80 failed (98: Address already in use)
```

`1/2` means one container is running and one is not. The second nginx got **"Address already in use"**, the same error two programs get on one ordinary machine. One namespace has one table of listening ports, and the first nginx already holds 80 in it. Kubernetes keeps restarting the second (the status cycles to `CrashLoopBackOff`), and it will never succeed. Different port numbers are fine: an app on 80 and a sidecar on 9090 is normal.

```bash
# [mac]
kubectl delete pod clash
```

So a **Pod** is a group of one or more containers sharing one network namespace (one IP, one loopback, one port table) and a hostname, each with its own files.

### Can you look inside the Pod's namespace?

Act IV 01 said `kubectl exec mypod -- ip addr` would show you a Pod's network. Try it on `web`:

> **Predict first —** will `kubectl exec deploy/web -- ip addr` show the Pod's interfaces?

```bash
# [mac]
kubectl exec deploy/web -- ip addr
```

```
exec: "ip": executable file not found in $PATH
```

It fails. `kubectl exec` enters **all** of the container's namespaces, including its files (`mnt`), and the nginx image has no `ip` program. Production images are usually this bare. Act IV 01's line holds only for images that have `ip`. Instead, borrow the node's tools: `ip netns exec` runs the node's own `ip` inside the Pod's namespace, exactly as in Act IV:

```bash
# [node]
ip netns exec $NS ip -4 -o addr show eth0
```

```
11: eth0    inet 10.244.1.38/24 brd 10.244.1.255 scope global eth0
```

<details>
<summary>Another way, from your Mac: borrow a container with <code>kubectl debug</code></summary>

`kubectl debug` adds a temporary extra container, an **ephemeral container**, to the running Pod. It brings its own image (netshoot, full of tools) and joins the Pod's namespaces like every other container. `--target=nginx` also lets it see nginx's processes. `-it` means interactive: keep input open (`-i`) and give it a terminal (`-t`). It needs the Pod's full name, and first prints a line starting `Targeting container "nginx"`, which is normal:

```bash
# [mac]
kubectl debug -it <web-pod-name> --image=nicolaka/netshoot --target=nginx
```

```bash
# [pod] — inside the debug shell
ip -4 -o addr show eth0
ss -tlnp
exit
```

```
11: eth0    inet 10.244.1.38/24 brd 10.244.1.255 scope global eth0

State   Local Address:Port   Process
LISTEN  0.0.0.0:80           users:(("nginx",pid=1,fd=6),…)
```

Same `eth0`, same IP, and nginx on port 80: tools nginx never had, inside its namespace. The ephemeral container stays listed on the Pod until the Pod is deleted. [Lesson 08b](08b-kubectl-debug.md) takes `kubectl debug` apart properly.

</details>

**Clean up:**

```bash
# [mac]
kubectl delete deployment web
```

Type `exit` in the node shell too.

> **Check yourself —** the `web` Pod's nginx crashes and is restarted. Its `pause` doesn't. Does the Pod's IP change? Does its hostname?

<details>
<summary>Answer</summary>

Neither. The network namespace is pinned and wired, and `pause` still holds the hostname namespace. The new nginx joins pause's namespaces (`/proc/<pause-pid>/ns/net`, `uts`, `ipc`), so it gets the same IP and the same hostname. Both change only when the whole Pod is replaced, because a new Pod means a new pinned namespace and a new pause.

</details>

> **You understand this when you can** find a Pod's pinned namespace with `crictl inspectp`, list what lives in it with `ip netns pids`, and show that only `pause` remains while the app is down. Say what the pin keeps and what `pause` keeps, make a second container fail with "Address already in use" and explain why, and read a bare image's interfaces with `ip netns exec`.

**New words:** pin · `pause` · sidecar (and the `net`, `uts`, `mnt`, `ipc` namespaces, above)

**Where you are now** — The Pod has an `eth0` with `10.244.1.38`, in a namespace containerd pinned. But a fresh namespace has only `lo` (Act IV 01). Who plugged in the cable, chose that address, and wrote the route out?

---

← Prev: **[You ask, the cluster does](01b-desired-state.md)** · ↑ **[Act V overview](README.md)** · Next: **[CNI — the veth-pair installer](03-cni.md)** →
