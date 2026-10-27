# Talking to the cluster — kubectl

You can already run two kinds of command against your cluster: `docker exec` into a node, and `kubectl`. The first you understand from Act IV. The second you've been copying blind. This lesson opens it up: where `kubectl` sends its requests, what it is asking for, and how to read any `kubectl` command you meet.

```mermaid
flowchart LR
  YOU["you: kubectl"] -->|HTTPS| API["API server + etcd"]
  API --> N["nodes"]
  classDef here stroke-width:3px;
  class YOU,API here;
```

*This lesson: you, and the one program you talk to.*

### Two confusing messages

Here are two real outputs from the first time this cluster was used:

```
$ kubectl get pods
No resources found in default namespace.
```

```
$ kubectl get pods
Error in configuration: context was not found for specified context: kind-netlab
```

Eleven Pods were running both times.

> **Predict first —** one of these two messages means `kubectl` reached the cluster and got an answer. The other means it never got there. Which is which?

<details>
<summary>Answer</summary>

The first one reached the cluster. It asked a real question and got a real answer ("nothing here"), just about the wrong place. The second never left your Mac: `kubectl` couldn't find out *where* the cluster is.

</details>

Each message has a cause, and each cause is a part of `kubectl` worth knowing.

### Where does kubectl send its requests?

`kubectl` reads one file to find the cluster: the **kubeconfig**. Look at the part it is using right now:

```bash
# [mac]
kubectl config view --minify
```

```
clusters:
- cluster:
    certificate-authority-data: DATA+OMITTED
    server: https://127.0.0.1:49906
  name: kind-netlab
contexts:
- context:
    cluster: kind-netlab
    user: kind-netlab
  name: kind-netlab
current-context: kind-netlab
users:
- name: kind-netlab
  user:
    client-certificate-data: DATA+OMITTED
    client-key-data: DATA+OMITTED
```

Three parts:

- **`server`** is an HTTPS address, as in Act III. Your port number will differ.
- **`certificate-authority-data`** is the CA that `kubectl` checks the server's certificate against (Act III 05). The **`client-certificate-data`** is new: in TLS, the client can show a certificate too, and that's how the cluster knows who *you* are. (`DATA+OMITTED` hides the actual keys.)
- **A context** is a named pair: *this cluster, as this user*. `current-context` picks which one `kubectl` uses.

`127.0.0.1:49906` is on your Mac. kind forwards it into the control-plane node, where the API server listens on port 6443:

```bash
# [mac]
docker port netlab-control-plane
```

```
6443/tcp -> 127.0.0.1:49906
```

**Which file?** By default `~/.kube/config`. If the `KUBECONFIG` environment variable is set, that file instead. That explains the second message: `kubectl` was reading a kubeconfig file with no `kind-netlab` context in it, so it had no address to send to. Check which file you're using, then select the context:

```bash
# [mac]
echo $KUBECONFIG                          # empty means ~/.kube/config
kubectl config get-contexts               # every context in that file; * marks the current one
kubectl config use-context kind-netlab    # select this cluster
```

```
CURRENT   NAME          CLUSTER       AUTHINFO      NAMESPACE
*         kind-netlab   kind-netlab   kind-netlab
```

### What is it asking for?

Every `kubectl` command is one HTTPS request to the API server. Add `-v=6` (more detail in the output) to see it:

```bash
# [mac]
kubectl get pods -n kube-system -v=6 2>&1 | grep GET
```

```
"Response" verb="GET" url="https://127.0.0.1:49906/api/v1/namespaces/kube-system/pods?limit=500" status="200 OK"
```

`kubectl get pods -n kube-system` is literally `GET /api/v1/namespaces/kube-system/pods`. It's the same HTTPS `GET` as Act III, and the answer comes back as JSON that `kubectl` prints as a table.

> **Predict first —** Nodes don't belong to any Kubernetes namespace. What URL will `kubectl get nodes -v=6` request?

```bash
# [mac]
kubectl get nodes -v=6 2>&1 | grep GET
```

```
"Response" verb="GET" url="https://127.0.0.1:49906/api/v1/nodes?limit=500" status="200 OK"
```

There's no `namespaces/…` part, because a node is cluster-wide.

### Why "No resources found in default namespace"?

The URL above contains `namespaces/kube-system`. Objects in Kubernetes are kept in **Kubernetes namespaces**, which work like folders. If you don't name one, `kubectl` uses the folder called `default`, and nothing of yours is in it yet. Here are the folders a new cluster has:

```bash
# [mac]
kubectl get namespaces
```

```
NAME                 STATUS   AGE
default              Active   2d3h
kube-node-lease      Active   2d3h
kube-public          Active   2d3h
kube-system          Active   2d3h
local-path-storage   Active   2d3h
```

The cluster's own Pods are in `kube-system` (and kind's storage helper is in `local-path-storage`). So:

```bash
# [mac]
kubectl get pods                  # the default folder: nothing yet
kubectl get pods -n kube-system   # one folder
kubectl get pods -A               # every folder (-A = all namespaces)
```

**The name clash:** a Kubernetes namespace has **nothing to do** with the network namespaces from Act IV. A Kubernetes namespace is a folder for objects in the API server. A network namespace is a private network stack in a node's kernel. When this act says "namespace" it means network namespace unless it says Kubernetes namespace.

### Reading any kubectl command

Nearly every command has the same shape:

```
kubectl   get      pods     coredns-bc9d49fb7-tc7ss   -n kube-system   -o wide
          verb     type     name (optional)           options
```

| Verb | Does | Example |
|---|---|---|
| `get` | List things, or one thing | `kubectl get nodes` |
| `describe` | One thing in detail, with **Events** at the bottom (the "why") | `kubectl describe node netlab-worker` |
| `logs` | What a container printed | `kubectl logs -n kube-system <coredns-pod>` |
| `exec` | Run a command inside a container | `kubectl exec -it <pod> -- sh` |
| `create` · `apply` | Make things (from flags, or from a file) | `kubectl create deployment web --image=nginx` |
| `delete` | Remove things | `kubectl delete deployment web` |

| Option | Means |
|---|---|
| `-n <folder>` · `-A` | One Kubernetes namespace · all of them |
| `-o wide` | Add columns, including IP and NODE |
| `-o yaml` | The whole object, every field |
| `-l app=web` | Only objects with this label |
| `--` | The end of kubectl's options. Everything after it is the command to run inside the container |

Types have short names: `po` (pods), `svc` (services), `no` (nodes), `ns` (namespaces), `deploy` (deployments). `kubectl api-resources` lists them all.

You can now read the long command from the last lesson: `kubectl get pods -A -o custom-columns='POD:…,CREATED-BY:…'` means "list Pods in every folder, and print only these two fields of each".

### Three places to type

Every command in this act runs in one of three places. (Lesson 00 had a fourth, `# [lab]`, its netshoot container, used only there.) Each command block says which, and the prompt tells you where you are:

| Label | Where | How you get there | Prompt looks like |
|---|---|---|---|
| `# [mac]` | Your Mac's terminal | Open a terminal | your usual prompt |
| `# [node]` | Inside a node | `docker exec -it netlab-worker bash` | `root@netlab-worker:/#` |
| `# [pod]` | Inside a Pod, like an app | `kubectl run net --rm -it --image=nicolaka/netshoot -- bash` | shows the Pod's name, `net` |

**`[node]`** stands in for logging into a real machine. On a real cluster this is SSH, or the cloud's own remote-login tool. kind only makes it a `docker exec`. Inside a node you have its routes, its iptables and `crictl`, but no `kubectl`. Try it:

```bash
# [mac]
docker exec -it netlab-worker bash
```

```bash
# [node]
hostname
ip -4 -o addr show eth0
exit
```

```
netlab-worker
11: eth0    inet 172.19.0.2/16 brd 172.19.255.255 scope global eth0
```

That's the node's own address, on the Docker network.

**`[pod]`** is a throwaway Pod with every network tool in it. You stand exactly where an app would stand. `--rm` deletes the Pod when you `exit`. Try the third one:

> **Predict first —** you run the netshoot Pod. Which node will it land on, and will its IP look like the nodes' `172.19.0.x` or something else?

```bash
# [mac]
kubectl run net --rm -it --image=nicolaka/netshoot -- bash
```

It prints *"All commands and output from this session will be recorded in container logs"* and *"If you don't see a command prompt, try pressing enter"*. Both are normal. Press Enter if the prompt doesn't appear. Inside it:

```bash
# [pod]
hostname
ip -4 -o addr show eth0
```

```
net
11: eth0    inet 10.244.1.18/24 brd 10.244.1.255 scope global eth0
```

While it runs, in a **second** Mac terminal:

```bash
# [mac]
kubectl get pod net -o wide
```

It's on `netlab-worker`, with a `10.244.1.x` address: a Pod address, not a node address. Why it never lands on the control plane is in the next lesson, and where that address came from is [the CNI lesson](03-cni.md). Type `exit` in the Pod and it's gone.

> **Check yourself —** you type `kubectl get pods -n kube-sytem` (a typo) and get `No resources found in kube-sytem namespace.` Did `kubectl` reach the cluster? And what is it telling you?

<details>
<summary>Answer</summary>

Yes, it reached the cluster. That message is an answer from the API server: "the folder `kube-sytem` has no Pods". Asking about a folder that doesn't exist just returns nothing. A connection problem looks different: a configuration error (no context, as above) or `connection refused` / `Unable to connect to the server`. So "No resources found" means *check what you asked for*. Connection errors mean *check where you're asking*.

</details>

> **You understand this when you can** find the API server's address in your kubeconfig and explain what a context is. Show with `-v=6` that a `kubectl` command is an HTTPS `GET`, and explain "No resources found in default namespace" when Pods are running. Read any `kubectl` command as verb, type, name and options, and run a command in each of the three places, saying which one you're in.

**New words:** kubeconfig · context · Kubernetes namespace (a folder, not a network namespace)

**Not in this act:** how the API server stores objects and checks who you are is [Act VI](../act-06-control-plane/README.md). Permissions (RBAC) are [Act IX](../act-09-identity/README.md).

**Where you are now** — You can ask the cluster what's there. Next, ask it for something. In Act IV, a container that died stayed dead. What happens here when you ask for an app, and then break it?

---

← Prev: **[A cluster on your laptop](01-lab-with-kind.md)** · ↑ **[Act V overview](README.md)** · Next: **[You ask, the cluster does](01b-desired-state.md)** →
