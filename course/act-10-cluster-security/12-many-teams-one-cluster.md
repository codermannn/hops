# Many teams, one cluster

A contractor is brought in to debug a payment failure in production. They need to read and change things in the `payments` namespace for about two hours. Then they must have no access at all.

Every tool you have so far gives you an awkward answer. A cluster-wide role is far too much. A namespace role is the right size, but nobody will remember to remove it on Friday. Meanwhile the platform team has a bigger version of the same problem: a dozen teams share this cluster, and each new namespace needs the same three things (a grant, a quota, a default-deny) or one team ends up able to starve or reach another.

This lesson builds both answers, **tenancy** and **expiring access**, from objects you already know.

> **Predict first —** commit to an answer for each before you scroll.
> **(a)** A group is bound to `edit` in one namespace. Can its members create Deployments in `kube-system`? Read Nodes?
> **(b)** The same members delete the namespace's default-deny `NetworkPolicy`. Is it still gone a few seconds later?
> **(c)** The namespace has a quota on `requests.cpu`. A member creates a Deployment whose containers declare no requests. What happens?
> **(d)** You put a 60-second expiry on a contractor's `RoleBinding`. How long after that is the access gone?
>
> The answers: (a) and (b) in "The cluster's way", (c) just after them, (d) in "Access that expires".

### The bench

Any cluster where you are the administrator, with Kyverno installed as in lesson 05. This lab used Kyverno v1.19.1 on the `netlab` cluster from Act V. People are simulated with impersonation: `--as alice --as-group team-b` makes the API server treat a request as coming from `alice`, a member of the group `team-b`. In a real cluster that group arrives as a claim in the person's login token; the API server's authorisation decision is the same either way.

### By hand

One team, one namespace, one grant:

```bash
# [mac]
kubectl create namespace shop-a
kubectl -n shop-a create rolebinding team-edit --clusterrole=edit --group=team-a
kubectl -n shop-a get resourcequota,networkpolicy
kubectl auth can-i create deployments -n shop-a --as alice --as-group team-a
```

```
namespace/shop-a created
rolebinding.rbac.authorization.k8s.io/team-edit created
No resources found in shop-a namespace.
yes
```

The grant works. But you did one of three jobs. There is no quota and no default-deny, so team A can create as many Pods as the nodes will hold, and every Pod can talk to every other namespace. Nothing is wrong yet; nothing is stopping it either. Multiply by twelve teams and by every namespace someone creates at 5 p.m. on a Friday, and some namespace will miss one of the three.

A rule that runs when a namespace is created fixes this, because it does not depend on anyone remembering.

### The cluster's way: a generate rule

Kyverno, from lesson 05, can do more than refuse. A **generate rule** creates other objects when something matches. Here it watches for a Namespace carrying a `team` label and creates the three objects for it.

Write the policy to `tenancy.yaml`. The three rules share one trigger; only the `generate` block differs:

```yaml
# [mac]  tenancy.yaml
apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: team-namespace-guardrails
spec:
  rules:
  - name: team-edit
    match:
      any:
      - resources:
          kinds: [Namespace]
          selector:
            matchExpressions:
            - {key: team, operator: Exists}
    generate:
      apiVersion: rbac.authorization.k8s.io/v1
      kind: RoleBinding
      name: team-edit
      namespace: "{{request.object.metadata.name}}"
      synchronize: true
      data:
        roleRef: {apiGroup: rbac.authorization.k8s.io, kind: ClusterRole, name: edit}
        subjects:
        - {apiGroup: rbac.authorization.k8s.io, kind: Group, name: "team-{{request.object.metadata.labels.team}}"}
  - name: team-quota
    match:
      any:
      - resources:
          kinds: [Namespace]
          selector:
            matchExpressions:
            - {key: team, operator: Exists}
    generate:
      apiVersion: v1
      kind: ResourceQuota
      name: team-quota
      namespace: "{{request.object.metadata.name}}"
      synchronize: true
      data:
        spec:
          hard: {pods: "10", requests.cpu: "2", requests.memory: 2Gi}
  - name: team-default-deny
    match:
      any:
      - resources:
          kinds: [Namespace]
          selector:
            matchExpressions:
            - {key: team, operator: Exists}
    generate:
      apiVersion: networking.k8s.io/v1
      kind: NetworkPolicy
      name: default-deny
      namespace: "{{request.object.metadata.name}}"
      synchronize: true
      data:
        spec:
          podSelector: {}
          policyTypes: [Ingress, Egress]
```

`synchronize: true` means Kyverno keeps each generated object equal to the rule and puts it back if it changes. The `{{ }}` parts are filled from the Namespace that triggered the rule: its name, and its `team` label, which becomes the group `team-<label>`.

Apply it. This fails, and the failure is the lesson:

```bash
# [mac]
kubectl apply -f tenancy.yaml
```

```
Error from server: error when creating "tenancy.yaml": admission webhook "validate-policy.kyverno.svc" denied the request: path: spec.rules[0].generate..: system:serviceaccount:kyverno:kyverno-background-controller requires permissions get for resource rbac.authorization.k8s.io/v1/RoleBinding in namespace {{request.object.metadata.name}}
```

Kyverno checks, when you write the policy, that its own ServiceAccount could do what the rule says. It can't: Kyverno ships with no right to create RoleBindings. This is the right behaviour, because a policy engine that could grant anything would be a privilege-escalation path. You grant exactly what the rules need, and no more, by labelling a ClusterRole so Kyverno's own role absorbs its rules (this is ClusterRole *aggregation*: a label says "merge me into that role"):

```yaml
# [mac]  kyverno-generate-rbac.yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: kyverno-generate-tenancy
  labels:
    rbac.kyverno.io/aggregate-to-background-controller: "true"
    rbac.kyverno.io/aggregate-to-admission-controller: "true"
rules:
- apiGroups: [rbac.authorization.k8s.io]
  resources: [rolebindings]
  verbs: [get, list, watch, create, update, delete]
- apiGroups: [rbac.authorization.k8s.io]
  resources: [clusterroles]
  resourceNames: [edit]
  verbs: [bind]
- apiGroups: [""]
  resources: [resourcequotas]
  verbs: [get, list, watch, create, update, delete]
- apiGroups: [networking.k8s.io]
  resources: [networkpolicies]
  verbs: [get, list, watch, create, update, delete]
```

Note the `bind` verb on the single ClusterRole `edit`. Kubernetes stops anyone creating a binding to a role they don't already hold, unless they hold `bind` on that role. Here it is scoped to one role by name, not "any role".

```bash
# [mac]
kubectl apply -f kyverno-generate-rbac.yaml
sleep 5
kubectl apply -f tenancy.yaml
printf 'apiVersion: v1\nkind: Namespace\nmetadata:\n  name: shop-b\n  labels: {team: b}\n' | kubectl apply -f -
sleep 10
kubectl -n shop-b get rolebinding,resourcequota,networkpolicy
```

```
NAME                                              ROLE               AGE
rolebinding.rbac.authorization.k8s.io/team-edit   ClusterRole/edit   10s

NAME                       REQUEST                                                 LIMIT   AGE
resourcequota/team-quota   pods: 0/10, requests.cpu: 0/2, requests.memory: 0/2Gi           10s

NAME                                           POD-SELECTOR   AGE
networkpolicy.networking.k8s.io/default-deny   <none>         10s
```

One label, three objects. Now answer (a). What can `team-b` do?

```bash
# [mac]
kubectl auth can-i create deployments -n shop-b --as alice --as-group team-b
kubectl auth can-i create deployments -n shop-b --as alice --as-group team-c
kubectl auth can-i create deployments -n kube-system --as alice --as-group team-b
kubectl auth can-i get nodes --as alice --as-group team-b
```

```
yes
no
no
no
```

The grant is exactly the namespace and nothing else. Nodes are not namespaced, so no namespaced binding can reach them.

Now (b). Members of the team hold `edit`, and `edit` includes `NetworkPolicy`. Check what they can touch, then delete the default-deny as `alice`:

```bash
# [mac]
for v in "create rolebindings" "delete resourcequotas" "delete networkpolicies"; do
  echo -n "$v: "; kubectl -n shop-b auth can-i $v --as alice --as-group team-b
done
kubectl -n shop-b --as alice --as-group team-b delete networkpolicy default-deny
sleep 6
kubectl -n shop-b get networkpolicy
```

```
create rolebindings: no
delete resourcequotas: no
delete networkpolicies: yes
networkpolicy.networking.k8s.io "default-deny" deleted from shop-b namespace
NAME           POD-SELECTOR   AGE
default-deny   <none>         6s
```

The team may delete the policy and it is back within seconds (its age shows 6 s). They cannot widen their own access (no `rolebindings`) or lift their own quota. That is `synchronize: true` doing the work that, by hand, a person would have to do.

Now (c). The quota counts requests, so a Pod that declares none is refused:

```bash
# [mac]
kubectl -n shop-b --as alice --as-group team-b create deployment bare --image=registry.k8s.io/pause:3.10
sleep 4
kubectl -n shop-b describe rs | grep -m1 -i forbidden
```

```
deployment.apps/bare created
  Warning  FailedCreate  4s    replicaset-controller  Error creating: pods "bare-6b47df864b-4529h" is forbidden: failed quota: team-quota: must specify requests.cpu for: pause; requests.memory for: pause
```

The Deployment is accepted and no Pod ever appears. A Deployment makes its Pods through a ReplicaSet, and the refusal lands on that object, not in the command you typed, which is where this usually costs someone an afternoon. The fix is for the team to write requests.

Two behaviours are worth knowing before you rely on this. A Namespace that existed before the policy gets nothing until it changes. A namespace given the label later is picked up, and the three objects appear within ten seconds. And **removing the label deletes all three objects**, including the team's access:

```bash
# [mac]
kubectl create namespace shop-c
kubectl label namespace shop-c team=c
sleep 10; kubectl -n shop-c get rolebinding,resourcequota,networkpolicy -o name
kubectl label namespace shop-c team-
sleep 6; kubectl -n shop-c get rolebinding,resourcequota,networkpolicy
```

```
rolebinding.rbac.authorization.k8s.io/team-edit
resourcequota/team-quota
networkpolicy.networking.k8s.io/default-deny
No resources found in shop-c namespace.
```

The rule is "this namespace is a team namespace", and when that stops being true the generated objects go with it.

### Access that expires

The contractor is a person, not a group, and the grant is temporary. Kyverno's cleanup controller deletes any object that carries a `cleanup.kyverno.io/ttl` label once that time has passed. A time-limited grant is a RoleBinding with that label:

```bash
# [mac]
kubectl -n shop-b create rolebinding contractor-bob --clusterrole=edit --user=bob
kubectl -n shop-b label rolebinding contractor-bob cleanup.kyverno.io/ttl=60s
date +%T
kubectl auth can-i create deployments -n shop-b --as bob
```

```
rolebinding.rbac.authorization.k8s.io/contractor-bob created
rolebinding.rbac.authorization.k8s.io/contractor-bob labeled
13:31:19
yes
```

For two hours use `2h`, for a day `24h`; this lab used 60 seconds. In the lab the first attempt did not expire at all. The cleanup controller's log held the reason:

```
doesn't have required permissions for deletion
```

The cleanup controller has the same kind of gap the background controller did: Kyverno cannot delete RoleBindings until you say so.

```yaml
# [mac]  kyverno-cleanup-rbac.yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: kyverno-ttl-rolebindings
  labels:
    rbac.kyverno.io/aggregate-to-cleanup-controller: "true"
rules:
- apiGroups: [rbac.authorization.k8s.io]
  resources: [rolebindings]
  verbs: [get, list, watch, delete]
```

Apply it, recreate the binding with its label (the controller reads its permissions when the label appears, hence the delete and the pause), and check after the TTL:

```bash
# [mac]
kubectl apply -f kyverno-cleanup-rbac.yaml
kubectl -n shop-b delete rolebinding contractor-bob
sleep 20
kubectl -n shop-b create rolebinding contractor-bob --clusterrole=edit --user=bob
kubectl -n shop-b label rolebinding contractor-bob cleanup.kyverno.io/ttl=60s
date +%T
sleep 90
date +%T
kubectl -n shop-b get rolebinding
kubectl auth can-i create deployments -n shop-b --as bob
```

```
13:33:27
13:35:01
NAME        ROLE               AGE
team-edit   ClusterRole/edit   4m4s
no
```

This is (d). At 94 seconds the binding was gone and `bob` could do nothing. The sweep is periodic, so "gone by" is the guarantee, not "gone at the second". Plan a margin, and never use this to enforce a limit measured in seconds.

What the expiry does *not* do: it removes the permission, not what the person already started. A debug container, a Pod, a port-forward in progress, a token they minted: all outlive the binding. Who ran what, during those two hours, is the audit log of lesson 10. The label also has to be written by someone: `team-b` cannot create RoleBindings, so only the platform team can issue a grant, which is the point.

### Tear it down

```bash
# [mac]
kubectl delete namespace shop-a shop-b shop-c
kubectl delete clusterpolicy team-namespace-guardrails
kubectl delete clusterrole kyverno-generate-tenancy kyverno-ttl-rolebindings
```

> **Check yourself**
>
> 1. A contractor needs `edit` in `payments` for a day. Which object do you create, with which label, and which Kyverno permission must exist first for the expiry to work?
> 2. Someone removes the `team` label from a team's namespace. What happens to the team's access, quota and default-deny?
> 3. An engineer in `team-b` says they deleted their default-deny and "it came back". Is that a bug?
> 4. `kubectl apply -f tenancy.yaml` is refused with "requires permissions get for resource ...RoleBinding". Whose permissions are missing, and which kinds does the whole policy need them on?
> 5. The contractor's binding has expired. Name two things they could still be running.

> **You understand this when you can** say what a namespace role grants and what it cannot reach; write a generate rule that gives every labelled namespace its grant, quota and default-deny; explain why Kyverno needs its own RBAC to do it; and give a person a time-limited binding that really expires, and say what the expiry leaves behind.

**New words:** tenancy · per-namespace grant · generate rule · expiring access · impersonation

**Not in this lesson:** recording what the contractor did (lesson 10), an approval step before a grant is issued, and tenants that need a whole control plane of their own (a cluster per team or a virtual cluster). Argo CD applying each team's repo is 12b.

**Where you are now:** a new team namespace arrives with its grant, quota and default-deny, and a person's access can be made to end without anyone remembering.

**Which raises:** the platform's own deployer, Argo CD, holds rights over the whole cluster, so a team repo that ships a ClusterRole gets it. **So how do you let teams deploy from their own repos without letting them deploy anything?**

---

↑ **[Act X overview](README.md)** · Prev: **[Secrets from outside the cluster](11-secrets-from-outside.md)** · Next: **[A repo per team](12b-a-repo-per-team.md)** →
