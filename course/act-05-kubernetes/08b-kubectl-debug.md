# A shell beside the app — ephemeral containers

Question 5 of [the debugging method](08-debugging.md) needed `ss` inside a Pod whose image didn't have it, so you borrowed the node's `ss` through `ip netns exec`. That worked because kind lets you `docker exec` into any node. On a real cluster you usually can't log in to the machines at all. You only have `kubectl`.

So how do you look inside a bare app from your Mac? This is the first of three short lessons on `kubectl debug`, one tool each.

```mermaid
flowchart LR
  YOU["your Mac"] -- "kubectl debug" --> D["?"]
  subgraph P["the app's Pod"]
    A["app (no shell)"]
  end
  D -.-> P
```

*This lesson: getting a shell next to a running app.*

### An app with nothing in it

Real images are often bare: no shell and no tools, just the program. The CoreDNS image is one (lesson 05's DNS server, already on your nodes), so run a copy of it as an ordinary app called `quiet`:

```bash
# [mac]
kubectl create deployment quiet --image=registry.k8s.io/coredns/coredns:v1.14.2
kubectl rollout status deployment quiet
kubectl get pods -l app=quiet -o wide
```

```
NAME                    READY   STATUS    RESTARTS   AGE   IP            NODE
quiet-66856474f-nxh4l   1/1     Running   0          5s    10.244.1.61   netlab-worker
```

Use your Pod's name wherever this lesson writes `<quiet-pod>`. Try to get in:

```bash
# [mac]
kubectl exec <quiet-pod> -- sh
```

```
error: … exec: "sh": executable file not found in $PATH
```

No shell to run, and no tools to run in it.

### By hand, from the node

You've done this before: on the node, everything about a Pod is a process and a namespace. Open a node shell and find the app's process. `crictl inspect` reports the process ID of a container's main program:

```bash
# [mac] — second terminal
docker exec -it netlab-worker bash
```

```bash
# [node]
C=$(crictl ps --name coredns --label io.kubernetes.pod.namespace=default -q)
PID=$(crictl inspect --output go-template --template '{{.info.pid}}' $C); echo $PID
ps -o pid,user,comm -p $PID
```

```
22700

    PID USER     COMMAND
  22700 65532    coredns
```

(The `--label` leaves out the cluster's own CoreDNS Pods in `kube-system`. User `65532` is just the unprivileged user the image runs as.) Now its files and its network. Every process has `/proc/<pid>/root`, its root directory as *it* sees it. And `ip netns identify` names the network namespace a process is in (lesson 02's pinned file):

```bash
# [node]
ls /proc/$PID/root/
NS=$(ip netns identify $PID); echo $NS
ip netns exec $NS ss -lnup
```

```
bin  boot  coredns  dev  etc  home  lib  proc  product_uuid  root  run  sbin  sys  tmp  usr  var

cni-918956df-3185-a741-da04-77bddc7aa602

State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
UNCONN 0      0                  *:53              *:*    users:(("coredns",pid=22700,fd=7))
```

The app's files, and the app listening on port 53, using only the node's tools. Type `exit`. Now do it with nothing but `kubectl`.

### The cluster's way: an ephemeral container

`kubectl debug` adds an **ephemeral container** to a running Pod: a temporary extra container, with an image you choose.

Two options matter here:

- `--target=coredns` (the app container's name, which `kubectl create deployment` took from the image) puts your container in the same **PID namespace** as that container. A PID namespace is a private numbering of processes, so sharing it lets you see the app's.
- `--container=dbg` names your container.

You could open it interactively with `-it`, as lesson 02's optional box did. Here it runs `sleep`, so it stays up while you send it one command at a time with `kubectl exec -c dbg`:

```bash
# [mac]
kubectl debug <quiet-pod> --image=nicolaka/netshoot --target=coredns --container=dbg -- sleep 3600
sleep 5                                     # let it start
```

```
Targeting container "coredns". If you don't see processes from this container it may be because the container runtime doesn't support this feature.
```

> **Predict first —** from the node, the app was PID 22700. What PID will it have inside `dbg`? And `ls /` in `dbg`: whose files?

```bash
# [mac]
kubectl exec <quiet-pod> -c dbg -- ps -o pid,user,comm
kubectl exec <quiet-pod> -c dbg -- ls /
kubectl exec <quiet-pod> -c dbg -- ss -lnup
```

```
PID   USER     COMMAND
    1 65532    coredns
   27 root     sleep
   37 root     ps

bin  dev  etc  home  lib  lib64  media  mnt  opt  proc  product_uuid  root  run  sbin  srv  sys  tmp  usr  var

UNCONN 0      0                  *:53              *:*    users:(("coredns",pid=1,fd=7))
```

(The `ls` output is on one line here; yours prints one name per line.)

- **The same process, a different number.** The node calls it 22700. Inside the `coredns` container's PID namespace, which `dbg` joined, it's **PID 1**. Then come `dbg`'s own `sleep` and the `ps` you just ran.
- **Files are not shared.** `ls /` shows netshoot's own files. Lesson 02 found that every container keeps its own `mnt` namespace, and an ephemeral container is no exception.
- **The network is shared**: the app's socket on port 53.

### And the app's files?

From the node, `/proc/<pid>/root` showed them. Inside `dbg`, the app is PID 1, so its files should be at `/proc/1/root/`.

> **Predict first —** you add a second debug container, `plain`, the same way but with `--profile=baseline`. Can `plain` and `dbg` both read `/proc/1/root/`?

```bash
# [mac]
kubectl debug <quiet-pod> --profile=baseline --image=nicolaka/netshoot --target=coredns --container=plain -- sleep 3600
sleep 5
kubectl exec <quiet-pod> -c plain -- ls /proc/1/root/
kubectl exec <quiet-pod> -c dbg -- ls /proc/1/root/
```

```
ls: /proc/1/root/: Permission denied

bin  boot  coredns  dev  etc  home  lib  proc  product_uuid  root  run  sbin  sys  tmp  usr  var
```

Both run as root, yet only `dbg` is allowed. What's different between them?

```bash
# [mac]
kubectl get pod <quiet-pod> -o jsonpath='{range .spec.ephemeralContainers[*]}{.name}: {.securityContext}{"\n"}{end}'
```

```
dbg: {"capabilities":{"add":["SYS_PTRACE"]}}
plain:
```

Linux splits root's powers into about forty named pieces called **capabilities**. A container's root starts with only a default handful, 14 on this cluster, and `SYS_PTRACE` isn't one of them. `SYS_PTRACE` is the capability debuggers use to look inside other processes, and reading another process's `/proc/<pid>/root` needs it. ([Act X 01](../act-10-cluster-security/01-what-a-container-may-do.md) takes capabilities apart.)

`kubectl debug` decides what to grant with a **profile**, a preset of permissions. The default, `general`, added `SYS_PTRACE` to `dbg`. `baseline` left `plain` with the defaults. Lesson 08d meets the other profiles.

### Can you take it away?

```bash
# [mac]
kubectl get pod <quiet-pod> -o jsonpath='containers: {.spec.containers[*].name}  ephemeral: [{.spec.ephemeralContainers[*].name}]{"\n"}'
```

```
containers: coredns  ephemeral: [dbg plain]
```

They sit in their own list, `ephemeralContainers`.

> **Predict first —** you're done. Can you remove `dbg`, the way lesson 01b's `kubectl patch` removed a field?

```bash
# [mac]
kubectl patch pod <quiet-pod> --type=json -p '[{"op":"remove","path":"/spec/ephemeralContainers/0"}]'
```

```
The Pod "quiet-66856474f-nxh4l" is invalid: spec: Forbidden: pod updates may not change fields other than `spec.containers[*].image`, …
```

A running Pod's spec is almost frozen. Ephemeral containers go in through a separate path on the API, `…/pods/<name>/ephemeralcontainers` (lesson 01a showed that every `kubectl` command is a request to a path). A sub-path like that is a **subresource**, with rules of its own. Ask it directly:

```bash
# [mac]
kubectl patch pod <quiet-pod> --subresource=ephemeralcontainers --type=json \
  -p '[{"op":"remove","path":"/spec/ephemeralContainers/0"}]'
```

```
The Pod "quiet-66856474f-nxh4l" is invalid: spec.ephemeralContainers: Forbidden: existing ephemeral containers "dbg" may not be removed
```

Kubernetes doesn't allow it. An ephemeral container can be added, **never removed or changed, and never restarted**. Stop the `sleep` programs from `dbg`, and see what's left:

```bash
# [mac]
kubectl exec <quiet-pod> -c dbg -- sh -c 'kill $(pgrep -x sleep)'
sleep 3
kubectl get pod <quiet-pod> -o jsonpath='{range .status.ephemeralContainerStatuses[*]}{.name}: exitCode={.state.terminated.exitCode}{"\n"}{end}'
```

```
dbg: exitCode=143
plain: exitCode=143
```

Both stopped, and both stay listed, finished. Why both? `dbg` and `plain` each joined the `coredns` container's PID namespace, so they share it: `pgrep -x sleep` in `dbg` found `plain`'s `sleep` too. (`143` is 128 + 15: ended by signal 15, SIGTERM, the polite kill. Act IV 01b met `137`, 128 + 9, the forced one.) The only way to be rid of them is to replace the Pod. Delete it and the Deployment makes a fresh one from its template, which never mentioned them:

```bash
# [mac]
kubectl delete pod <quiet-pod>
kubectl rollout status deployment quiet
kubectl get pods -l app=quiet -o jsonpath='{.items[0].metadata.name} ephemeral: [{.items[0].spec.ephemeralContainers[*].name}]{"\n"}'
```

```
quiet-66856474f-xz9mc ephemeral: []
```

**From here, `<quiet-pod>` means this new Pod.**

### What `kill 1` means from inside

> **Predict first —** in a new debug container, you run `kill 1`. Lesson 01b says the app will restart. What happens to your debug container?

```bash
# [mac]
kubectl debug <quiet-pod> --image=nicolaka/netshoot --target=coredns --container=dbg -- sleep 3600
sleep 5
kubectl exec <quiet-pod> -c dbg -- kill 1
sleep 5
kubectl get pods -l app=quiet
kubectl get pod <quiet-pod> -o jsonpath='{range .status.ephemeralContainerStatuses[*]}{.name}: exitCode={.state.terminated.exitCode}{"\n"}{end}'
```

```
NAME                    READY   STATUS    RESTARTS     AGE
quiet-66856474f-xz9mc   1/1     Running   1 (5s ago)   17s

dbg: exitCode=137
```

The app restarted (`RESTARTS 1`). And `dbg` died with it: `137`, killed outright. When PID 1 of a PID namespace exits, the kernel ends every other process in that namespace, and `dbg` lived there. It's never restarted, so `kubectl exec -c dbg` now says `container not found`. One command crashed the app and took your shell with it.

**Clean up:**

```bash
# [mac]
kubectl delete deployment quiet
```

> **Check yourself —** after debugging, a colleague says "I'll just delete the debug container". Can they? And what's the one way to get a Pod without it?

<details>
<summary>Answer</summary>

No. Ephemeral containers can only be added: the subresource refuses to remove or change one, and a finished one stays listed in the Pod's status. The only way to a Pod without it is a new Pod: delete this one and let its Deployment make a fresh one from the template, which never had the debug container.

</details>

> **You understand this when you can** look inside a bare Pod by hand from its node, then from your Mac with `kubectl debug --target`. Say why the app is PID 1 in one view and not the other, why `ls /` shows your files, why reading `/proc/1/root` needs `SYS_PTRACE` and which profile grants it, show that the container can't be removed, and say what `kill 1` does to it.

**New words:** ephemeral container · PID namespace · capability · profile · subresource

**Where you are now** — An ephemeral container needs a running app to sit beside. What if the app crashes a second after it starts, every time?

---

← Prev: **[The debugging method](08-debugging.md)** · ↑ **[Act V overview](README.md)** · Next: **[A copy of the Pod](08c-debug-copy.md)** →
