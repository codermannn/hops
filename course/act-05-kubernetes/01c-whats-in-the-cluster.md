# What's in the cluster — objects and their forms

In lesson 01b you typed one line, `kubectl create deployment web --image=nginx --replicas=2`, and the cluster kept your app running even while you broke it. To do that, the cluster has to remember what you asked for. Where does it keep that, and in what shape?

One picture answers both questions: an office that keeps paper forms in a filing cabinet.

| In an office | In the cluster |
|---|---|
| a type of form: a passport form, a tax form | a **kind**: Pod, Deployment, Node |
| one filled-in form | an **object**: your `web` Deployment |
| the filing cabinet | etcd |
| the clerk who checks each form before filing it | the API server |
| the blank form's layout: which boxes it has, and what goes in each | the kind's **schema** |

From here on, the lesson uses the real names on the right.

```mermaid
flowchart LR
  YOU["you: kubectl"] -->|"an object"| API["API server"]
  API -->|"checks it against the kind's schema"| API
  API -->|"stores it"| E["etcd"]
  classDef here stroke-width:3px;
  class API,E here;
```

*This lesson: what the cluster keeps, and who checks it.*

### The kinds

`kubectl api-resources` (lesson 01a) lists every kind this cluster accepts. `--no-headers` drops the title line, and `wc -l` counts the lines that are left:

```bash
# [mac]
kubectl api-resources --no-headers | wc -l
```

```
      67
```

That's 67 kinds. Your count may differ by a few, because installing things adds kinds. You've met the word before: lesson 01a called `pods` in `kubectl get pods` a *type*. That type is the kind, written in lowercase and plural: type `pods`, kind `Pod`.

Here are the kinds this course uses, with where each is taught. The table is for looking up later, not for learning now. All 67 are on one page, [Every built-in kind](kinds.md).

| Kind | What it is | Taught in |
|---|---|---|
| Pod | containers sharing one network namespace | [Act V 02](02-pod-networking.md) |
| Deployment | keeps N copies of a Pod running | [01b](01b-desired-state.md) |
| ReplicaSet | keeps the count for one Pod design; made by a Deployment | [01d](01d-who-made-it.md) |
| DaemonSet | one Pod on every node | [01](01-lab-with-kind.md) |
| StatefulSet, Job | Pods with fixed names and disks; Pods that run once | [Act VII 07](../act-07-workloads/07-the-other-workload-kinds.md) |
| Node | one machine of the cluster | [01](01-lab-with-kind.md) |
| Namespace | a folder for objects | [01a](01a-talking-to-the-cluster.md) |
| Event | a note about what happened to an object | [01b](01b-desired-state.md) |
| Service | one steady address for changing Pods | [04](04-services.md) |
| Ingress | routes web requests by host name | [06](06-ingress.md) |
| NetworkPolicy | which Pods may talk to which | [07](07-network-policy.md) |
| ConfigMap, Secret | settings and passwords for Pods | [Act VII 05](../act-07-workloads/05-configuration.md) |
| ServiceAccount, Role | who a Pod is, and what it may do | [Act IX 06](../act-09-identity/06-rbac-and-abac.md) |
| CustomResourceDefinition | adds a new kind | [06b](06b-gateway-api.md) |

### One object

Look at an object you already have: the Node `netlab-worker`. `-o yaml` prints the whole object. `grep -E '^[a-z]'` keeps only the lines that start at the left edge, which are its top-level sections:

```bash
# [mac]
kubectl get node netlab-worker -o yaml | grep -E '^[a-z]'
```

```
apiVersion: v1
kind: Node
metadata:
spec:
status:
```

Almost every object has these sections. The first two lines together say which kind this is, so there are four parts:

| Part | On a paper form | Holds |
|---|---|---|
| `apiVersion` and `kind` | the title at the top | which kind of object this is |
| `metadata` | the name box | its name, its namespace, its labels |
| `spec` | the boxes you fill in | what you want to be true |
| `status` | the "office use only" box | what is true now, written by the cluster |

You never wrote this Node. The installer and the kubelet did. When you make an object, you write the first three parts, and the cluster's programs write `status`. The API server also adds a few `metadata` fields, and fills in a default for any `spec` field you left empty. You'll see that happen below. (A few kinds have no `spec` or no `status`.)

**The name clash:** the `kind:` field has nothing to do with kind, the tool that built your cluster. It only names the type of object.

### Get one wrong

Last night a deploy script sent a Pod for a report job. The job should run once and stop. This morning it had been restarting all night. Its file has one typo:

```
restartPolicyy: Never
```

One `y` too many. `restartPolicy` tells the kubelet what to do when the program ends, and `Never` means "leave it stopped". (The script made a bare Pod. A Job, the usual kind for work that runs once, would have refused this file outright, because a Job's Pods must say `Never` or `OnFailure`. That's [Act VII 07](../act-07-workloads/07-the-other-workload-kinds.md).)

> **Predict first —** you send the same file with `kubectl apply`. Does the API server store it, refuse it, or fix it?

`-f -` means "read the file from standard input" (`STDIN` in the output), which here is the lines up to `EOF`:

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: once
spec:
  restartPolicyy: Never
  containers:
  - name: job
    image: busybox
    command: ["sh", "-c", "echo done"]
EOF
```

```
Error from server (BadRequest): error when creating "STDIN": Pod in version "v1" cannot be handled as a Pod: strict decoding error: unknown field "spec.restartPolicyy"
```

Refused. The Pod schema has no field called `restartPolicyy`, so the API server sent it back, and nothing was stored.

So how did the deploy script get it stored? `kubectl` asks the API server to be strict, meaning "refuse any field you don't recognise". The deploy script didn't ask, so it got the API server's default, which is milder: warn, then store it anyway. `--validate=warn` makes `kubectl` ask for that milder treatment, so you can see what the script saw.

> **Predict first —** this time the Pod is stored, with a warning. What does the stored Pod say about restarting?

```bash
# [mac]
kubectl apply --validate=warn -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: once
spec:
  restartPolicyy: Never
  containers:
  - name: job
    image: busybox
    command: ["sh", "-c", "echo done"]
EOF
```

```
Warning: unknown field "spec.restartPolicyy"
pod/once created
```

Stored, with a warning. Wait 40 seconds, long enough for a few restarts, and look:

```bash
# [mac]
sleep 40
kubectl get pod once
kubectl get pod once -o yaml | grep 'restartPolicy:'
```

```
NAME   READY   STATUS    RESTARTS      AGE
once   1/1     Running   3 (23s ago)   40s
  restartPolicy: Always
```

`STATUS` flips between `Running`, `Completed` and `CrashLoopBackOff` as the program starts, prints `done` and ends. `RESTARTS` is the column to read: three already. And the stored Pod says `Always`. Here is what the API server did:

1. It found a field it didn't know, `restartPolicyy`, and dropped it.
2. It found the real field, `restartPolicy`, empty, and filled in the default, `Always`.
3. It stored the Pod, and sent back a warning that the script never showed anyone.

So the script needs to ask for strict checking. With `kubectl`, that's `--validate=strict`, which is already the default. Other programs ask for the same thing with a setting called `fieldValidation=Strict`.

### Where the schemas are kept

Two things here sound alike, so set them side by side:

| What | Example | Kept in |
|---|---|---|
| an **object** | your Pod `once` | etcd |
| a kind's **schema** | "a Pod has a field called `restartPolicy`" | built-in kinds: in the API server's code; added kinds: in etcd |

The schemas of the built-in kinds are written into the API server's own code. They come with the program, which is why a new version of Kubernetes can bring new kinds and new fields.

`kubectl explain` asks the API server for the schema of one field:

```bash
# [mac]
kubectl explain pod.spec.restartPolicy | head -9
```

```
KIND:       Pod
VERSION:    v1

FIELD: restartPolicy <string>
ENUM:
    Always
    Never
    OnFailure

```

`<string>` means the field takes text. `ENUM` lists the only three values allowed, and anything else is refused.

Kinds you install later bring their own schemas. Each arrives as a CustomResourceDefinition, which is itself an object, stored in etcd. You'll install your first in the Gateway lesson ([06b](06b-gateway-api.md)).

### Tear down

```bash
# [mac]
kubectl delete pod once
kubectl get pod once
```

```
pod "once" deleted from default namespace
Error from server (NotFound): pods "once" not found
```

> **Check yourself —** `kubectl explain deployment.spec.replicas` says the field is `<integer>`, a whole number. A teammate writes `replicas: two`. Does the API server store it? And would `--validate=warn` change the answer?

<details>
<summary>Answer</summary>

It's refused, with or without `--validate=warn`:

```
Error from server (BadRequest): error when creating "STDIN": Deployment in version "v1" cannot be handled as a Deployment: json: cannot unmarshal string into Go struct field DeploymentSpec.spec.replicas of type int32
```

"Cannot unmarshal string … of type int32" means "this field takes a number, and you wrote text". `--validate=warn` only softens one rule, the one about fields the API server doesn't know. `replicas` is a field it does know, and `two` is the wrong type of value for it, so the object can't be stored at all.

</details>

> **You understand this when you can** say what an object, a kind and a schema are, using the forms picture. Name an object's four parts and say who fills in each. Explain why the typo was refused by `kubectl apply` but stored for the deploy script, and read any field's rules with `kubectl explain`.

**New words:** object · `kind:` field (the type of object, not the kind tool) · schema

**Not in this act:** how the API server stores objects in etcd ([Act VI 01](../act-06-control-plane/01-the-api-server-is-a-filesystem.md)), and designing a new kind yourself ([Act VII 09](../act-07-workloads/09-adding-a-kind.md)).

**Where you are now** — You can read any object and say what each part holds. But the cluster holds objects you never made: `kubectl get pods -n kube-system` lists ten Pods. And in lesson 01b, a Pod you deleted came straight back. Who is making those?

---

← Prev: **[You ask, the cluster does](01b-desired-state.md)** · ↑ **[Act V overview](README.md)** · Next: **[Who made it?](01d-who-made-it.md)** →
