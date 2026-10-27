# A cluster on your laptop — kind

The last lesson ended with a parts list: four programs on every machine (CNI plugin, container runtime, kubelet, kube-proxy) and a control plane once for the cluster. To see them work you need a real cluster, which means several Linux machines. This lesson gets you one in about a minute, on your laptop, and then has you go and find the parts.

```mermaid
flowchart LR
  YOU["you: kubectl"] --> CP["control plane"]
  CP --> N1["node 1"]
  CP --> N2["node 2"]
  classDef here stroke-width:3px;
  class N1,N2,CP here;
```

*This lesson: the machines themselves.*

### Where do you get several Linux machines?

There are three obvious ways, and each is a real option people use:

| Option | What you'd do | The catch |
|---|---|---|
| Virtual machines | Run 2–3 Linux VMs on your laptop | Gigabytes of memory each, minutes to build |
| A cloud cluster | Rent one (EKS, GKE, AKS) | An account, a bill, and nodes you can't easily open up |
| **kind** | Make each "machine" a Docker container | Not quite real machines (the table below says exactly how) |

**kind** stands for *Kubernetes IN Docker*. Each node is a Docker container running a full Linux system: its own network namespace, its own interfaces and routes, and the four per-node programs. That works because a node is mostly *namespaces plus programs*, which is exactly what you learned a container is in Act IV.

The big win for this course: a kind node is a container, so `docker exec` drops you inside it. Every node-level command in this act (`ip route`, `iptables`, `conntrack`) runs on a real Linux kernel doing real Kubernetes networking.

### Build it

You run these on your Mac, in any folder. Docker Desktop must be running. Install the two tools:

```bash
# [mac]
docker info >/dev/null 2>&1 && echo "Docker is up" || echo "start Docker Desktop first"
brew install kind kubectl          # Homebrew — see brew.sh if you don't have it
```

`kind` builds and deletes clusters. `kubectl` talks to a cluster once it exists. [The next lesson](01a-talking-to-the-cluster.md) is all about it.

Describe the cluster you want in a file: one control-plane node and one worker. The extra lines on the control plane are for the Ingress lesson later. They open ports 80 and 443 from your Mac into that node.

```bash
# [mac]
cat > kind-2node.yaml <<'EOF'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
    kubeadmConfigPatches:
      - |
        kind: InitConfiguration
        nodeRegistration:
          kubeletExtraArgs:
            node-labels: "ingress-ready=true"
    extraPortMappings:
      - containerPort: 80
        hostPort: 80
        protocol: TCP
      - containerPort: 443
        hostPort: 443
        protocol: TCP
  - role: worker
EOF
```

> **Predict first —** this file describes two nodes and says nothing about Pods. When the cluster is up, how many Docker containers will `docker ps` show? And how many Pods will already be running, before you've asked for any?

Create it. The `--image` flag pins the Kubernetes version, for reasons in the box below:

```bash
# [mac]
kind create cluster --name netlab --config kind-2node.yaml --image kindest/node:v1.36.1
docker ps --filter name=netlab --format '{{.Names}}'
kubectl get nodes -o wide
```

```
netlab-worker
netlab-control-plane

NAME                   STATUS   ROLES           VERSION   INTERNAL-IP
netlab-control-plane   Ready    control-plane   v1.36.1   172.19.0.3
netlab-worker          Ready    <none>          v1.36.1   172.19.0.2
```

**Two containers, and they are the two nodes.** Each one has an address on a Docker network called `kind` (`172.19.0.x`; yours may differ). Those are the nodes' own IPs, like a real machine's address on its office network.

If `kind create` hangs, fails or leaves a node `NotReady`, open the recovery box at the end of this lesson.

<details>
<summary>Why pin <code>kindest/node:v1.36.1</code>? (Short version: use it as written.)</summary>

Without `--image`, kind installs whichever Kubernetes version *its own* release chose, so your cluster's version becomes a fact about the day you installed kind. Later acts need at least these:

| What needs it | Minimum | Why |
|---|---|---|
| [Act VI drill 5](../act-06-control-plane/diagnose.md) | server 1.29 | it uses `super-admin.conf`, which older versions don't have |
| [Act X lesson 04](../act-10-cluster-security/04-deciding-before-it-exists.md) | server 1.36 | `MutatingAdmissionPolicy` reached `v1` there |
| [Act V lesson 08b](08b-kubectl-debug.md) | `kubectl` 1.30 | `kubectl debug … --profile=…`. `kubectl version --client` shows yours |

Every recorded output in Acts V to X was captured on `v1.36.1`. If that tag has aged out, take the newest from [kind's release notes](https://github.com/kubernetes-sigs/kind/releases) and use it everywhere.

</details>

### What did kind just do?

`kind create cluster` printed one ✓ line per step. **You ran none of them.** kind did them all, and your file only adjusted a few (how many nodes, which ports). On a real cluster the same steps still happen, done by an admin or the cloud provider:

- **Ensuring node image:** `kindest/node` is a Linux system with the kubelet, containerd and `kubeadm` (Kubernetes' own installer) already inside.
- **Preparing nodes:** two containers started from that image, on the Docker network `kind`.
- **Writing configuration:** kind wrote the cluster's settings into the nodes, for `kubeadm` to read. `kubeadm` is not one of the eight jobs. It is an installer: it runs once, builds the control plane, and exits.
- **Starting control-plane:** `kubeadm` started the API server, etcd, the scheduler and the controllers on the control-plane node.
- **Installing CNI:** kind installed its CNI plugin, called **kindnet**, on every node (job 1 from the last lesson).
- **Installing StorageClass:** a Pod's own filesystem is thrown away with the Pod, so a program that must keep data (a database) asks the cluster for a disk. Something has to create that disk on request. kind installs a small helper for this, `local-path-provisioner`, which makes a directory on the node's own disk. On a cloud cluster the same request creates a disk from the cloud (an AWS EBS volume, for example), which survives the machine. Nothing in this act uses storage; Act VII teaches it, and this helper is only here so that it works later.
- **Joining worker nodes:** the worker registered with the control plane.
- **Set kubectl context:** kind told `kubectl` where the cluster is. The next lesson opens that file.

### Go and find the parts

The last lesson said each node runs four programs. Check. `docker exec` runs a command inside a container, and here that container is a node:

```bash
# [mac]
docker exec netlab-worker ps -eo pid,comm | grep -E 'containerd$|kubelet|kube-proxy|kindnetd'
docker exec netlab-worker ls /opt/cni/bin
```

```
    130 containerd
    242 kubelet
    416 kube-proxy
    461 kindnetd

host-local
loopback
portmap
ptp
```

| Job | Program | Found |
|---|---|---|
| 1 · build each Pod's network | the CNI plugin | `ptp` and `host-local` in `/opt/cni/bin` (and `kindnetd`, which sets them up) |
| 2 · start programs | the container runtime | `containerd` |
| 3 · start, watch, restart | the kubelet | `kubelet` |
| 4 · front-door NAT rules | kube-proxy | `kube-proxy` |

**There is no Docker inside a node.** The node runs `containerd` directly. So your Pods' containers are *not* Docker containers, and `docker ps` on your Mac can't see them. To list them you ask containerd, with its own tool `crictl`:

```bash
# [mac]
docker exec netlab-control-plane crictl pods --state ready
```

```
POD ID          CREATED      STATE   NAME                                           NAMESPACE
d1094603bd441   2 days ago   Ready   local-path-provisioner-855c7b7774-ftmnp        local-path-storage
50b9dedc6cb53   2 days ago   Ready   kindnet-2xbpn                                  kube-system
fe9258fb91c90   2 days ago   Ready   kube-proxy-d2fbt                               kube-system
d11a3b40d8add   2 days ago   Ready   kube-controller-manager-netlab-control-plane   kube-system
3341825cd8f1c   2 days ago   Ready   kube-scheduler-netlab-control-plane            kube-system
b9e6989c97077   2 days ago   Ready   kube-apiserver-netlab-control-plane            kube-system
db33e1a5d29e6   2 days ago   Ready   etcd-netlab-control-plane                      kube-system
```

One line per Pod on that node. (The NAMESPACE column is a *Kubernetes* namespace, a folder for objects, not a network namespace. The next lesson explains the clash.) Two CoreDNS Pods also run, on whichever node they landed, so yours may list nine here. The worker has the rest:

```bash
# [mac]
docker exec netlab-worker crictl pods --state ready
```

So `docker ps` shows **two** containers and the cluster runs **eleven** Pods: the Pods are inside the nodes.

```mermaid
flowchart TB
  MAC["your Mac<br/>docker ps sees 2 containers"]
  subgraph VM["Docker Desktop's Linux VM: one kernel, shared"]
    subgraph CPN["node container: netlab-control-plane · 172.19.0.3"]
      CPP["containerd → its Pods<br/>(the control plane and more)"]
    end
    subgraph WKN["node container: netlab-worker · 172.19.0.2"]
      WKP["containerd → its Pods"]
    end
  end
  MAC -->|"docker exec · kubectl"| VM
```

### Where did eleven Pods come from? Your file only described nodes

Your file said "two nodes" and nothing about Pods. Yet the cluster is already running eleven. None came from you. They are the cluster's own machinery, running as Pods. Ask each Pod what created it (copy this as is; the next lesson teaches you to read commands like it):

```bash
# [mac]
kubectl get pods -A -o custom-columns='POD:.metadata.name,CREATED-BY:.metadata.ownerReferences[0].kind'
```

The answers fall into three groups:

| Created by | Pods | Meaning |
|---|---|---|
| `Node` | `etcd`, `kube-apiserver`, `kube-scheduler`, `kube-controller-manager` | **Static Pods.** `kubeadm` wrote four files into `/etc/kubernetes/manifests/` on the control-plane node, and the kubelet runs every file in that folder as a Pod. These four *are* the control plane. |
| `DaemonSet` | `kube-proxy` ×2, `kindnet` ×2 | A **DaemonSet** means "one copy on every node". Two nodes, so two of each: jobs 1 and 4 on every machine. |
| `ReplicaSet` | `coredns` ×2, `local-path-provisioner` | A **Deployment** means "keep N copies running somewhere". It works through a helper object called a ReplicaSet ([Act VII](../act-07-workloads/01-pod-to-deployment.md) explains why). CoreDNS is job 5, with two copies. |

4 + 2 + 2 + 2 + 1 = 11. You can see the four control-plane files directly:

```bash
# [mac]
docker exec netlab-control-plane ls /etc/kubernetes/manifests/
```

```
etcd.yaml  kube-apiserver.yaml  kube-controller-manager.yaml  kube-scheduler.yaml
```

How the control plane can run as Pods before there is a control plane to ask is a fair question. It belongs to [Act VI](../act-06-control-plane/README.md).

### kind and a real cluster: what is different

kind is a real cluster built from different parts. These are the only places it differs from a production one such as AWS EKS:

| | kind, on your laptop | A real cluster (e.g. EKS) |
|---|---|---|
| **Nodes** | Docker containers sharing one kernel | Virtual machines, each with its own kernel |
| **Containers** | Two layers: Pods run *inside* a node container | One layer: Pods run directly on the VM |
| **Network between nodes** | A Docker network | The cloud provider's own network |
| **Control plane** | Four Pods you can open | Run by AWS, hidden |
| **Getting into a node** | `docker exec` | Logging in to the VM (SSH, or the cloud's remote-login tool) |
| **CNI plugin** | kindnet | The cloud's own plugin |

**Everything inside a node is the same:** the kubelet, containerd, Pods as network namespaces with veths, kube-proxy's NAT rules, CoreDNS. That is where this act spends its time, which is why kind is enough.

> **Check yourself —** `docker ps` on your Mac shows two containers, but `kubectl get pods -A` lists eleven Pods. Where are the other nine "containers", and why can't Docker see them?

<details>
<summary>Answer</summary>

They aren't other Docker containers. Every Pod runs *inside* one of the two node containers, started by that node's own `containerd`. Docker on your Mac only knows about the containers it started itself, which are the two nodes. To see inside, you ask the node's containerd: `docker exec netlab-control-plane crictl pods`. On a real cluster there is no outer layer: the nodes are VMs, and the Pods run straight on them.

</details>

**Clean up:** nothing. Keep `netlab` running. Every lesson in Acts V to XI uses it. (`kind delete cluster --name netlab` removes it whenever you're done.)

> **You understand this when you can** create the two-node `netlab` cluster, find the four per-node programs inside a node with `docker exec`, and say where each of the eleven starting Pods came from (static Pod, DaemonSet or Deployment), when your file described only nodes. Explain why `docker ps` shows two containers, and name what kind does differently from a real cluster.

**New words:** kind · static Pod · DaemonSet · Deployment · `crictl`

**Where you are now** — You have a cluster, and you've found its parts. But you ran two `kubectl` commands without knowing how they reach the cluster. If you'd typed `kubectl get pods` without `-A`, it would have said *"No resources found"* while eleven Pods ran. Why?

<details>
<summary>If cluster creation fails: the recovery path</summary>

`kind create cluster` either works in about a minute or fails in one of four ways.

**It hangs on "Ensuring node image".** kind is downloading a node image of about a gigabyte, and a slow download looks like a hang. Pull it yourself first, where you can see progress, using the same tag:

```bash
# [mac]
docker pull kindest/node:v1.36.1
kind create cluster --name netlab --config kind-2node.yaml --image kindest/node:v1.36.1
```

**It fails on a port that is already taken.** The config asks for host ports 80 and 443. If something holds one (another kind cluster, a local web server), find it and stop it:

```bash
# [mac]
kind get clusters
docker ps --filter publish=80 --filter publish=443
```

**A node never leaves `NotReady`: too little memory.** A two-node cluster wants at least 4 GB given to Docker Desktop (*Settings → Resources*):

```bash
# [mac]
docker info --format '{{.MemTotal}}'   # bytes; want about 4e9 or more
```

**A node sits at `NotReady` with plenty of memory.** `NotReady` is the kubelet saying "I have no working Pod network". Read its reason:

```bash
# [mac]
kubectl describe node netlab-worker | grep -A5 Conditions
kubectl get pods -n kube-system -o wide
```

Whatever happened, delete a half-built cluster before retrying, because it keeps its containers and ports:

```bash
# [mac]
kind delete cluster --name netlab
```

</details>

A second cluster, with kindnet swapped for another CNI plugin, is in [Pod to Pod, across nodes](03b-pod-to-pod.md), once you know what a CNI is.

---

← Prev: **[Why Kubernetes exists](00-why-kubernetes.md)** · ↑ **[Act V overview](README.md)** · Next: **[Talking to the cluster](01a-talking-to-the-cluster.md)** →
