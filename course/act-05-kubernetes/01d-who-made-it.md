# Who made it? — owners

In lesson 01b you deleted a Pod, and a new one appeared within seconds. Lesson 01c showed that a Pod is an object: one record the API server checks and stores in etcd, like a form in a filing cabinet. So something sent the API server a new Pod, without being asked. What did that? And how did it know it was its job?

At work this is the on-call puzzle. A `payments` Pod is broken, so you delete it. A minute later there's a new one, just as broken. Delete that, and another appears. What keeps sending it, and what do you change to make it stop?

```mermaid
flowchart LR
  D["Deployment<br/>(you wrote it)"] -->|owns| R["ReplicaSet"]
  R -->|owns| P["Pod"]
  classDef here stroke-width:3px;
  class R here;
```

*This lesson: which object belongs to which, and which program keeps each one there.*

### A Pod that keeps coming back

Make a stand-in for the payments app, with one Pod. `kubectl create deployment` labels everything it makes `app=payments`, so `-l app=payments` lists only its Pods:

```bash
# [mac]
kubectl create deployment payments --image=nginx
kubectl rollout status deployment payments     # waits until the Pod is running
kubectl get pods -l app=payments
```

```
deployment.apps/payments created
Waiting for deployment "payments" rollout to finish: 0 out of 1 new replicas have been updated...
Waiting for deployment "payments" rollout to finish: 0 of 1 updated replicas are available...
deployment "payments" successfully rolled out
NAME                        READY   STATUS    RESTARTS   AGE
payments-56c654469c-xr4c9   1/1     Running   0          2s
```

Delete the Pod, as you would on call:

```bash
# [mac]
kubectl delete pod payments-56c654469c-xr4c9      # use your Pod's name
sleep 5
kubectl get pods -l app=payments
```

```
pod "payments-56c654469c-xr4c9" deleted from default namespace
NAME                        READY   STATUS    RESTARTS   AGE
payments-56c654469c-ptvrl   1/1     Running   0          7s
```

It's back, with a new name. Something sent the API server a new Pod.

### Ask the Pod who it belongs to

`kubectl describe` prints an object in an easy-to-read layout. One of its lines says which object this one belongs to, and `grep` picks it out:

```bash
# [mac]
kubectl describe pod payments-56c654469c-ptvrl | grep "Controlled By"
```

```
Controlled By:  ReplicaSet/payments-56c654469c
```

That line comes from a field in the Pod's `metadata`. Look at the field itself. `grep -A6` prints the line that matches and the six after it:

```bash
# [mac]
kubectl get pod payments-56c654469c-ptvrl -o yaml | grep -A6 ownerReferences
```

```
  ownerReferences:
  - apiVersion: apps/v1
    blockOwnerDeletion: true
    controller: true
    kind: ReplicaSet
    name: payments-56c654469c
    uid: 4968a36b-62a9-4e23-9104-347e0ea006f2
```

Each entry in that list is an **ownerReference**: the object this one belongs to, by kind, name and `uid` (the owner's unique ID). `controller: true` marks the owner that looks after it, and `describe` prints that entry as "Controlled By".

The owner is a **ReplicaSet**, an object that says "keep this many Pods of this design". One program looks after every ReplicaSet in the cluster: the ReplicaSet controller, one of the controllers from lesson 01b's Break 1, which run inside kube-controller-manager. It keeps counting the Pods that name each ReplicaSet as their owner. When it counts one too few, it sends the API server a new Pod. That's what made `ptvrl`.

> **Predict first —** the ReplicaSet is an object too. Does it belong to anything?

Ask it the same way, and then ask the Deployment. `|| echo "(no owner)"` prints a note when `grep` finds nothing:

```bash
# [mac]
kubectl describe replicaset payments-56c654469c | grep "Controlled By"
kubectl describe deployment payments | grep "Controlled By" || echo "(no owner)"
```

```
Controlled By:  Deployment/payments
(no owner)
```

The ReplicaSet belongs to your Deployment, and the Deployment belongs to nobody, because you wrote it. Here is the chain:

| Object | Belongs to | What makes it again if it's missing |
|---|---|---|
| Deployment `payments` | nobody | only you |
| ReplicaSet `payments-56c654469c` | the Deployment | the Deployment controller |
| Pod `payments-56c654469c-ptvrl` | the ReplicaSet | the ReplicaSet controller |

The names follow the chain too. The Pod's name is its ReplicaSet's name plus a random ending. The ReplicaSet's name is the Deployment's name plus a fingerprint of the Pod design. That's why lesson 01b saw a new middle part when you changed the template.

### Break the middle

> **Predict first —** delete the ReplicaSet. Does it stay gone? What happens to its Pod?

```bash
# [mac]
kubectl delete replicaset payments-56c654469c
sleep 5
kubectl get replicaset,pods -l app=payments
```

```
replicaset.apps "payments-56c654469c" deleted from default namespace
NAME                                  DESIRED   CURRENT   READY   AGE
replicaset.apps/payments-56c654469c   1         1         1       5s

NAME                            READY   STATUS    RESTARTS   AGE
pod/payments-56c654469c-krm9p   1/1     Running   0          5s
```

Both are new: each is 5 seconds old. The Deployment controller saw that the Deployment had no ReplicaSet, and made one from the same design. Same design, same fingerprint, same name. The new ReplicaSet had no Pods, so the ReplicaSet controller made one, `krm9p`. The old Pod, `ptvrl`, is gone too: deleting a ReplicaSet normally takes its Pods with it. The next section shows what does that.

So, on call: deleting a Pod or a ReplicaSet doesn't help, because the object above it gets it made again. The change goes at the top, on the object that belongs to nobody. Fix the Deployment, or scale it to 0. And first find out why the Pod was broken.

### Delete the top

When you deleted the Deployment in lesson 01b, its Pods went with it. When you delete an object, the API server removes only that object. Afterwards, another controller in kube-controller-manager, the **garbage collector**, deletes every object whose ownerReference names it. That's what removed `ptvrl` above.

You can see it's a separate step, because you can switch it off. `--cascade=orphan` means "delete only this object, and leave the ones that belong to it":

```bash
# [mac]
kubectl delete deployment payments --cascade=orphan
sleep 3
kubectl get deployment,replicaset,pods -l app=payments
kubectl describe replicaset payments-56c654469c | grep "Controlled By" || echo "(no owner)"
```

```
deployment.apps "payments" deleted from default namespace
NAME                                  DESIRED   CURRENT   READY   AGE
replicaset.apps/payments-56c654469c   1         1         1       8s

NAME                            READY   STATUS    RESTARTS   AGE
pod/payments-56c654469c-krm9p   1/1     Running   0          8s
(no owner)
```

The Deployment is gone, and the ReplicaSet and its Pod are still there. Instead of deleting the ReplicaSet, the garbage collector removed its ownerReference, so it now belongs to nobody. Now delete the ReplicaSet the normal way:

```bash
# [mac]
kubectl delete replicaset payments-56c654469c
sleep 5
kubectl get pods -l app=payments
```

```
replicaset.apps "payments-56c654469c" deleted from default namespace
No resources found in default namespace.
```

The garbage collector deleted its Pod, and nothing came back, because nothing owned the ReplicaSet any more. That's also the tear-down: every payments object is gone.

### The cluster's own Pods

Lesson 01 asked each Pod in `kube-system` what created it. That column was the ownerReference:

```bash
# [mac]
kubectl get pods -n kube-system -o custom-columns='POD:.metadata.name,OWNER:.metadata.ownerReferences[0].kind'
```

```
POD                                            OWNER
coredns-589f44dc88-2gxn9                       ReplicaSet
coredns-589f44dc88-4nfj9                       ReplicaSet
etcd-netlab-control-plane                      Node
kindnet-brxj4                                  DaemonSet
kindnet-wxqrj                                  DaemonSet
kube-apiserver-netlab-control-plane            Node
kube-controller-manager-netlab-control-plane   Node
kube-proxy-d47m2                               DaemonSet
kube-proxy-lktvq                               DaemonSet
kube-scheduler-netlab-control-plane            Node
```

You can now say what each owner means:

| Owner | Pods | Who made the owner |
|---|---|---|
| ReplicaSet | `coredns` ×2 | its Deployment `coredns`, which kubeadm wrote |
| DaemonSet | `kube-proxy` and `kindnet`, one per node | `kube-proxy`: kubeadm; `kindnet`: the kind tool |
| Node | `etcd` and the other three control-plane Pods | the kubelet runs them from the files in `/etc/kubernetes/manifests/` (lesson 01), and sends a copy of each to the API server, naming its own Node as owner |

> **Check yourself —** you delete the Pod `kube-proxy-d47m2`. What comes back, and which controller makes it? Then: what would deleting the `kube-proxy` DaemonSet with `--cascade=orphan` leave behind, and what would happen the next time one of those Pods was deleted?

<details>
<summary>Answer</summary>

A new `kube-proxy-…` Pod comes back on the same node, because a DaemonSet keeps one Pod per node. The DaemonSet controller makes it, and its ownerReference names the DaemonSet `kube-proxy`. After the orphaning delete, both kube-proxy Pods keep running with no owner, so the garbage collector leaves them alone. But the next time one is deleted, nothing makes a replacement, and that node goes without kube-proxy. Deleting one kube-proxy Pod is safe to try. The orphaning delete is not: without kube-proxy, nothing keeps that node's Service rules up to date (lesson 04).

</details>

> **You understand this when you can** find any Pod's owner with `kubectl describe`, and follow the chain up to the object that belongs to nobody. Say what deleting each link of a Deployment's chain does, and which controller cleans up what an owner leaves behind.

**New words:** ReplicaSet · ownerReference · garbage collector

**Not in this act:** why a Deployment works through ReplicaSets at all ([Act VII 01](../act-07-workloads/01-pod-to-deployment.md)), and how a controller watches and reacts ([Act VI 03](../act-06-control-plane/03-the-reconciliation-loop.md)).

**Where you are now** — You can follow any object to its owner. Next, go down from the API server to a node, and see what a Pod actually is there. In lesson 01b's Break 2, nginx died and nothing of yours was running in the Pod, yet the Pod kept its IP. What held it?

---

← Prev: **[What's in the cluster](01c-whats-in-the-cluster.md)** · ↑ **[Act V overview](README.md)** · Next: **[The Pod — one network namespace, shared](02-pod-networking.md)** →
