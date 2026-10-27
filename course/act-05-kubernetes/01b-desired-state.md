# You ask, the cluster does — desired state

In [lesson 00](00-why-kubernetes.md) you ran one app by hand and broke it twice. When the program crashed, nothing restarted it. When it came back at a new address, the front door kept sending everyone to the old one. A script couldn't help, because both breaks happened *after* the script had finished. You needed something that keeps checking.

This lesson asks Kubernetes for an app, then breaks it the same two ways.

```mermaid
flowchart LR
  YOU["you: kubectl"] --> API["API server + etcd"]
  API --- CTL["controllers"]
  API --- SCH["scheduler"]
  API --> KL["kubelet on a node"]
  classDef here stroke-width:3px;
  class API,CTL,SCH,KL here;
```

*This lesson: the programs that keep your app running.*

### Ask for an app

Two copies of the nginx web server:

```bash
# [mac]
kubectl create deployment web --image=nginx --replicas=2
kubectl rollout status deployment web     # waits until both copies are running
kubectl get deployment web
kubectl get pods -o wide
```

```
NAME   READY   UP-TO-DATE   AVAILABLE   AGE
web    2/2     2            2           4s

NAME                   READY   STATUS    RESTARTS   IP            NODE
web-7887448d46-25bfq   1/1     Running   0          10.244.1.21   netlab-worker
web-7887448d46-6759d   1/1     Running   0          10.244.1.22   netlab-worker
```

A **Deployment** is the object that says "keep this many copies of this Pod running". `READY 2/2` reads as *wanted 2, have 2*. You didn't say which node to use or which IPs to give out. Kubernetes picked both.

To watch changes happen live, open a **second** Mac terminal and leave this running there:

```bash
# [mac] — second terminal
kubectl get pods -o wide -w     # -w: keep watching and print each change
```

Glance at it after each break below. Press Ctrl-C to stop it when you clean up.

### Break 1: a Pod disappears

> **Predict first —** you delete one of the two Pods. What does `kubectl get pods` show a few seconds later: one Pod, or two? If two, does the new one have the old name and IP?

```bash
# [mac]
kubectl delete pod web-7887448d46-25bfq      # use one of your Pod names
sleep 5                                      # give it a few seconds
kubectl get pods -o wide
```

```
NAME                   READY   STATUS    RESTARTS   IP            NODE
web-7887448d46-6759d   1/1     Running   0          10.244.1.22   netlab-worker
web-7887448d46-b9czc   1/1     Running   0          10.244.1.23   netlab-worker
```

Two again, within seconds. The new one has **a new name and a new IP** (`.23`). It isn't the old Pod coming back. It's a replacement. Three of lesson 00's jobs just ran without you:

1. A **controller** (job 7, "keep N copies") noticed you wanted 2 and there was 1, and wrote a new Pod into the API server.
2. The **scheduler** (job 6, "pick a machine") chose a node for it.
3. The **kubelet** on that node (job 3) saw "a Pod assigned to me" and started it, with a fresh network namespace and a fresh address.

### Break 2: the program inside crashes

Now crash nginx inside a Pod, without deleting the Pod. PID 1 inside a container is its main program, and `kill 1` stops it:

> **Predict first —** this time, do you get a replacement Pod (new name, new IP) or something else?

```bash
# [mac]
kubectl exec web-7887448d46-6759d -- sh -c 'kill 1'
sleep 10
kubectl get pods -o wide
```

```
NAME                   READY   STATUS    RESTARTS      IP            NODE
web-7887448d46-6759d   1/1     Running   1 (13s ago)   10.244.1.22   netlab-worker
web-7887448d46-b9czc   1/1     Running   0             10.244.1.23   netlab-worker
```

**Same Pod, same name, same IP (`.22`)**, and `RESTARTS` went to 1. Only the program was restarted, inside the Pod that was already there. The Pod's own **events** (a log of what happened to it, at the bottom of `kubectl describe`) show who did it:

```bash
# [mac]
kubectl describe pod web-7887448d46-6759d | tail -6
```

```
  Normal  Scheduled  14s                default-scheduler  Successfully assigned default/web-7887448d46-6759d to netlab-worker
  Normal  Pulling    10s (x2 over 14s)  kubelet            spec.containers{nginx}: Pulling image "nginx"
  Normal  Created    8s (x2 over 12s)   kubelet            spec.containers{nginx}: Container created
  Normal  Started    8s (x2 over 12s)   kubelet            spec.containers{nginx}: Container started
```

The scheduler placed it once. The **kubelet** started the container twice (`x2`). No new Pod, no new placement.

So there are two kinds of "restart", with two different owners:

| What happened | Who fixes it | Pod name and IP |
|---|---|---|
| The program inside a Pod crashed | the **kubelet** on that node | kept |
| The whole Pod is gone (deleted, node died, replaced by a new version) | a **controller** and the **scheduler** | new |

If a program keeps crashing, the kubelet waits longer between restarts each time (10s, 20s, 40s, up to 5 minutes). That waiting shows as the status `CrashLoopBackOff`.

### Who picked the node?

Every placement is recorded as an **event**:

```bash
# [mac]
kubectl get events --field-selector reason=Scheduled
```

```
Normal   Scheduled   pod/web-7887448d46-b9czc   Successfully assigned default/web-7887448d46-b9czc to netlab-worker
```

All your Pods landed on `netlab-worker`, never on the control-plane node. That node carries a **taint**, a mark on the node that pushes ordinary Pods away:

```bash
# [mac]
kubectl describe node netlab-control-plane | grep Taints
```

```
Taints:             node-role.kubernetes.io/control-plane:NoSchedule
```

`NoSchedule` means "the scheduler places no Pods here unless they say they tolerate it". CoreDNS, kube-proxy and kindnet say so. (The control plane's own Pods are static Pods, run straight from files, so they never pass through the scheduler at all.) Your `web` doesn't, so it never lands there.

You can also choose the node yourself, with labels. A **label** is a `key=value` tag on any object. Every node has one with its own name, `kubernetes.io/hostname=netlab-worker`, and a **nodeSelector** says "only nodes with this label".

Where does the rule go? A Deployment holds a **template**: the description it stamps each new Pod from. Look at it:

```bash
# [mac]
kubectl get deployment web -o yaml
```

The output is long. This is the part that matters, trimmed:

```
spec:
  replicas: 2
  template:            ← the Pod pattern
    metadata:
      labels:
        app: web
    spec:              ← the Pod's own spec
      containers:
      - image: nginx
        name: nginx
```

That's why the path below is `spec.template.spec`: the Deployment's spec, its Pod template, and that template's Pod spec. Change the template and the Deployment makes new Pods from it. Copy the command as is:

> **Predict first —** you tell `web` to run only on `netlab-control-plane`. What happens to the new Pods?

```bash
# [mac]
kubectl patch deployment web -p '{"spec":{"template":{"spec":{"nodeSelector":{"kubernetes.io/hostname":"netlab-control-plane"}}}}}'
kubectl get pods
```

```
NAME                   READY   STATUS    RESTARTS
web-7887448d46-6759d   1/1     Running   1
web-7887448d46-b9czc   1/1     Running   0
web-7d4997b8c8-kjrt4   0/1     Pending   0
```

The new Pod is stuck `Pending`. Its name starts `web-7d4997b8c8` rather than `web-7887448d46`, because that middle part is a fingerprint of the template, and you just changed the template. `kubectl describe` says why it's stuck, in the Events at the bottom:

```bash
# [mac]
kubectl describe pod web-7d4997b8c8-kjrt4 | tail -3
```

```
  Warning  FailedScheduling  8s  default-scheduler  0/2 nodes are available: 1 node(s) didn't match Pod's node affinity/selector, 1 node(s) had untolerated taint(s). …
```

The worker doesn't match your selector, and the control plane is tainted. No node is allowed, so the Pod waits. The old Pods keep running meanwhile, because Kubernetes doesn't remove working copies until the new ones start. (That's a *rolling update*, in [Act VII](../act-07-workloads/02-rolling-updates.md).) Undo the pin (again, copy as is; it removes the `nodeSelector` line from the template):

```bash
# [mac]
kubectl patch deployment web --type=json -p '[{"op":"remove","path":"/spec/template/spec/nodeSelector"}]'
```

### What you asked for, and what is

Lesson 00 said you needed something that keeps comparing "what should be running" with "what is running". Here is that comparison, in the Deployment itself:

```bash
# [mac]
kubectl get deployment web -o jsonpath='wanted: {.spec.replicas}  have: {.status.readyReplicas}{"\n"}'
```

```
wanted: 2  have: 2
```

`spec` is what you asked for, stored in etcd through the API server. `status` is what is actually true, reported back by the programs doing the work. Every controller spends its life closing the gap between the two. Change the `spec` and watch them close it:

```bash
# [mac]
kubectl scale deployment web --replicas=3
sleep 5
kubectl get deployment web
```

```
NAME   READY   UP-TO-DATE   AVAILABLE   AGE
web    3/3     3            3           29s
```

You changed one number. You didn't start a Pod, pick a node or assign an IP. This is **desired state**: you write down what you want, and the cluster keeps making it true.

**Clean up:**

```bash
# [mac]
kubectl delete deployment web     # its Pods go with it
```

And Ctrl-C the watch in your second terminal.

> **Check yourself —** "A Pod's IP changes every time it restarts." True or false?

<details>
<summary>Answer</summary>

It depends which restart. If the **program** inside crashes, the kubelet restarts it in the same Pod, and the IP stays (Break 2: `.22` stayed `.22`). If the **Pod** is replaced (deleted, its node died, or a new version rolled out), the replacement is a new Pod with a new IP (Break 1: `.21` became `.23`). Pods are replaced all the time, so you should never configure anything to depend on a Pod's IP. [The Services lesson](04-services.md) shows what to use instead.

</details>

> **You understand this when you can** delete a Deployment's Pod and predict a replacement with a new name and IP, then crash a container and predict the same Pod with `RESTARTS 1` and the same IP, naming who handled each. Find which node a Pod was scheduled to and why the control plane is never chosen, make a Pod `Pending` with a nodeSelector and read why, and read `spec` against `status`.

**New words:** desired state (`spec` vs `status`) · scheduler · taint · label · nodeSelector

**Not in this act:** rolling updates ([Act VII 02](../act-07-workloads/02-rolling-updates.md)), health checks ([Act VII 03](../act-07-workloads/03-probes.md)), every way to steer scheduling ([Act VII 04](../act-07-workloads/04-scheduling.md)), and how controllers really work ([Act VI 03](../act-06-control-plane/03-the-reconciliation-loop.md)).

**Where you are now** — In Break 2 the program died, and for a moment nothing of yours was running in the Pod. Yet when nginx came back, the Pod still had `10.244.1.22`. Act IV 01 said a process would hold a Pod's namespace open. In lesson 00 a file did it: `ip netns add` pinned `app1`. Which is it here?

---

← Prev: **[Talking to the cluster](01a-talking-to-the-cluster.md)** · ↑ **[Act V overview](README.md)** · Next: **[The Pod — one network namespace, shared](02-pod-networking.md)** →
