# Debugging a locked-down Pod

Act V gave you `kubectl debug`: a shell beside a running app, with the app's network and, with the right profile, its processes. You used it on a cluster where you were the administrator and nothing stood in the way.

Lesson 03 then locked a namespace. This lesson asks what happens when the engineer who is on call for the service (and is *not* the cluster administrator) needs to debug a Pod in it at 3 a.m.

The answer is that the command fails, and it fails in more than one place. Each place is a guard you built on purpose. **A debug container is a write to the cluster, a new container in somebody else's Pod, so every rule about writes applies to it.** Three guards look at that write. None of them is a bug.

The lesson meets them in the order that is easiest to *learn*, which is not the order the API server runs them. The real order is the one lesson 04 drew:

| Order the API server runs them | Question it asks | What its refusal says |
|---|---|---|
| 1. RBAC | *who* may do this verb on this resource? | `cannot patch resource "pods/ephemeralcontainers"` |
| 2. Pod Security | does the Pod, as it would be after the write, break its namespace's level? | `violates PodSecurity "restricted:latest"` |
| 3. An admission policy | is this *particular* value acceptable? | `denied request: debug containers must use an approved image` |

> **Predict first —** commit to an answer for each before you scroll.
> **(a)** In a namespace that enforces `restricted`, you run `kubectl debug` with its default profile. Allowed, or refused? If refused, by what?
> **(b)** A read-only engineer runs `kubectl debug`. What is the first thing that refuses, and what does the error name?
> **(c)** You grant the one permission the error asked for, then run `kubectl debug -i` to get a shell. Does it work?
> **(d)** The debug container is admitted. You run `tcpdump` inside it. Does it capture?
>
> The answers: (a) is in "Guard one", (b) and (c) in "Guard two", and (d) at the end of "Guard one".

### The bench

Everything below is built from nothing on any cluster where you are the administrator, such as the `netlab` cluster from Act V. This lab used `kubectl` 1.37.

```bash
# [mac]
kubectl create namespace locked
kubectl label namespace locked pod-security.kubernetes.io/enforce=restricted
kubectl create serviceaccount oncall -n locked
kubectl create rolebinding oncall-view -n locked --clusterrole=view --serviceaccount=locked:oncall
```

`view` is Kubernetes' built-in read-only role. `oncall` is the engineer on call, as a ServiceAccount, because that is the cheapest identity to make for a lab.

The target is a Pod that passes `restricted`. It is the kind of Pod lesson 03 taught you to write:

```bash
# [mac]
kubectl apply -n locked -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata: {name: pay}
spec:
  securityContext: {runAsNonRoot: true, runAsUser: 10001, seccompProfile: {type: RuntimeDefault}}
  containers:
  - name: pay
    image: busybox:1.36
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    securityContext: {allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: {drop: ["ALL"]}}
EOF
kubectl wait -n locked --for=condition=Ready pod/pay --timeout=60s
```

```
pod/pay created
pod/pay condition met
```

### Guard one: admission, and the profile you did not choose

You are the administrator now, so RBAC is not in the way. Run the default.

```bash
# [mac]
kubectl debug -n locked pay --image=busybox:1.36 --target=pay -c g1 -- true
```

```
Error from server (Forbidden): pods "pay" is forbidden: violates PodSecurity "restricted:latest": allowPrivilegeEscalation != false (container "g1" must set securityContext.allowPrivilegeEscalation=false), unrestricted capabilities (container "g1" must set securityContext.capabilities.drop=["ALL"]; container "g1" must not include "SYS_PTRACE" in securityContext.capabilities.add)
```

(Kubectl also prints a `Targeting container` line and a non-root warning, which this lesson mostly cuts.)

Pod Security Admission checks a Pod on *update* as well as on create, and adding an ephemeral container is an update. The default profile, `general`, asks for `SYS_PTRACE`, which `restricted` refuses, and the error names both rules broken. (`-- true` exits at once, so these tests are about admission only. Each `-c` name is new, because an ephemeral container can never be removed or reused.)

Two different things share the names `baseline` and `restricted`, so keep them apart:

| | Pod Security **level** | `kubectl debug` **profile** |
|---|---|---|
| Where it is set | a label on the namespace | a flag on one command |
| Values | `privileged`, `baseline`, `restricted` | `general`, `baseline`, `restricted`, `netadmin`, `sysadmin` |

The debug profile called `restricted` was written to satisfy the namespace level of the same name. Try every profile against this namespace:

```bash
# [mac]
for p in general baseline netadmin sysadmin restricted; do
  echo -n "$p: "
  kubectl debug -n locked pay --image=busybox:1.36 --target=pay --profile=$p -c l-$p -- true 2>&1 \
    | grep -o 'violates PodSecurity "[^"]*"' || echo admitted
done
```

```
general: violates PodSecurity "restricted:latest"
baseline: violates PodSecurity "restricted:latest"
netadmin: violates PodSecurity "restricted:latest"
sysadmin: violates PodSecurity "restricted:latest"
restricted: admitted
```

One profile in five is admitted. Look at what it asks for:

```bash
# [mac]
kubectl get pod pay -n locked -o jsonpath='{.spec.ephemeralContainers[?(@.name=="l-restricted")].securityContext}{"\n"}'
```

```
{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"runAsNonRoot":true,"seccompProfile":{"type":"RuntimeDefault"}}
```

It is admitted, because it requests exactly what `restricted` requires. Look at what it costs you.

#### The capture that cannot capture

```bash
# [mac]
kubectl debug -n locked pay -i --image=nicolaka/netshoot --target=pay --profile=restricted -c n1 -- \
  sh -c 'grep CapEff /proc/self/status; tcpdump -i eth0 -c1 -n 2>&1 | head -2'
```

```
CapEff:	0000000000000000
tcpdump: eth0: You don't have permission to perform this capture on that device
(Attempt to create packet socket failed - CAP_NET_RAW may be required)
```

`CapEff` is the set of capabilities the process can use right now, and lesson 01 read it from `/proc`. It is all zeros. A packet capture needs a raw socket, a raw socket needs `CAP_NET_RAW`, and the one profile this namespace admits drops everything.

So the answer to (d) is no. This is the real trade: **in a `restricted` namespace you cannot capture packets.** The tools that need privilege (packet capture, `ptrace`, mounting) are exactly the ones the namespace exists to refuse. (Tools that need none, such as `ss` or `curl`, are not tested here.)

#### What each profile adds, measured

Is the zero a property of the profile, or of the target Pod, which runs as user 10001? Measure the profiles in an ordinary namespace with no policy, on a Pod that runs as root. (`sleep 12` waits for the short-lived containers to finish before their logs are read.)

```bash
# [mac]
kubectl create namespace open
kubectl run rootpay -n open --image=busybox:1.36 -- sleep 3600
kubectl wait -n open --for=condition=Ready pod/rootpay --timeout=60s
for p in baseline general netadmin sysadmin; do
  kubectl debug -n open rootpay --image=nicolaka/netshoot --target=rootpay --profile=$p -c x-$p -- \
    sh -c 'grep CapEff /proc/self/status' >/dev/null 2>&1
done
sleep 12
for p in baseline general netadmin sysadmin; do echo -n "$p  "; kubectl logs -n open rootpay -c x-$p; done
```

```
baseline  CapEff:	00000000a80425fb
general  CapEff:	00000000a80c25fb
netadmin  CapEff:	00000000a80435fb
sysadmin  CapEff:	000001ffffffffff
```

(`>/dev/null 2>&1` hides the attach noise, and the loop reads each container's output from `kubectl logs`.) Decode the differences bit by bit, as lesson 01 did:

| Profile | `CapEff` | What it adds over `baseline` |
|---|---|---|
| `baseline` | `a80425fb` | nothing: the 14 capabilities a debug container starts with (Act V counted the same 14), including `NET_RAW` |
| `general` (the default) | `a80c25fb` | `SYS_PTRACE` (bit 19) |
| `netadmin` | `a80435fb` | `NET_ADMIN` (bit 12) |
| `sysadmin` | `1ffffffffff` | everything, and so a privileged container |

`NET_RAW` is in the `baseline` set, so in an ordinary namespace even `baseline` can capture packets. The `restricted` namespace is what took it away.

Now the other half of the question. Run the strongest profile against the non-root Pod:

```bash
# [mac]
kubectl run pay -n open --image=busybox:1.36 --overrides='{"spec":{"securityContext":{"runAsNonRoot":true,"runAsUser":10001}}}' -- sleep 3600
kubectl wait -n open --for=condition=Ready pod/pay --timeout=60s
kubectl debug -n open pay --image=busybox:1.36 --target=pay --profile=sysadmin -c s1 -- sh -c 'grep CapEff /proc/self/status; id' >/dev/null 2>&1
sleep 8; kubectl logs -n open pay -c s1
```

```
CapEff:	0000000000000000
uid=10001 gid=0(root) groups=0(root)
```

`sysadmin` asks for every capability and the process has none. The debug container inherited the Pod's user, 10001, and a capability granted to a process that is not root is not *effective*. (`gid=0(root)` is only the group; the user is 10001.) So the zero in the `restricted` run had two possible causes, and this test isolates the second.

### Guard two: RBAC, one verb at a time

Now act as the engineer with the pager. The `--as` flag has the API server treat you as another identity, which shows you what they would see.

```bash
# [mac]
AS=--as=system:serviceaccount:locked:oncall
kubectl $AS -n locked get pods
kubectl $AS debug -n locked pay --image=busybox:1.36 --target=pay --profile=restricted -c d2 -- true
```

```
NAME   READY   STATUS    RESTARTS   AGE
pay    1/1     Running   0          10s
Error from server (Forbidden): pods "pay" is forbidden: User "system:serviceaccount:locked:oncall" cannot patch resource "pods/ephemeralcontainers" in API group "" in the namespace "locked"
```

Reading is fine, and the error names the subresource Act V showed. Grant that one verb:

```bash
# [mac]
kubectl create role debugger -n locked --verb=patch --resource=pods/ephemeralcontainers
kubectl create rolebinding oncall-debugger -n locked --role=debugger --serviceaccount=locked:oncall
kubectl $AS debug -n locked pay --image=busybox:1.36 --target=pay --profile=restricted -c d3 -- true
```

```
Targeting container "pay". If you don't see processes from this container it may be because the container runtime doesn't support this feature.
```

The container is admitted. Now ask for a shell with `-i`, which keeps standard input open (a real session adds `-t` for a terminal). The container above only ran `true`; this one is a shell that reads input. The `echo id |` stands in for a person typing, so the command can run without a terminal:

```bash
# [mac]
echo id | kubectl $AS debug -n locked pay -i --image=busybox:1.36 --target=pay --profile=restricted -c d5 -- sh
echo "exit code: $?"
```

```
Targeting container "pay". If you don't see processes from this container it may be because the container runtime doesn't support this feature.
All commands and output from this session will be recorded in container logs, including credentials and sensitive information passed through the command prompt.
If you don't see a command prompt, try pressing enter.
warning: couldn't attach to pod/pay, falling back to streaming logs: unable to upgrade connection: pods "pay" is forbidden: User "system:serviceaccount:locked:oncall" cannot create resource "pods/attach" in API group "" in the namespace "locked"
exit code: 0
```

This is the failure to remember. **It exits 0 and gives you no shell.** The container was created, which needed only `patch`. Attaching to it is a *second* request, `create` on `pods/attach`, and it was refused. Kubectl downgrades the refusal to a warning and falls back to reading logs, so a shell that wants input gets none and prints nothing. Look at the container:

```bash
# [mac]
kubectl get pod pay -n locked -o jsonpath='{.status.ephemeralContainerStatuses[?(@.name=="d5")].state}{"\n"}'
```

```
{"running":{"startedAt":"2026-11-05T04:01:13Z"}}
```

It is still running, with nobody attached, and it can never be removed. A script or a tired engineer reads "exit 0" as success.

`kubectl attach` shows the refusal as an error, not a warning:

```bash
# [mac]
kubectl $AS attach -n locked pay -c d3
```

```
error: unable to upgrade connection: pods "pay" is forbidden: User "system:serviceaccount:locked:oncall" cannot create resource "pods/attach" in API group "" in the namespace "locked"
```

Add the second verb to the Role and the same style of command works with no warning:

```bash
# [mac]
kubectl patch role debugger -n locked --type=json \
  -p '[{"op":"add","path":"/rules/-","value":{"apiGroups":[""],"resources":["pods/attach"],"verbs":["create"]}}]'
kubectl $AS debug -n locked pay -i --image=busybox:1.36 --target=pay --profile=restricted -c d6 -- sh -c 'id; echo done'
```

```
Targeting container "pay". If you don't see processes from this container it may be because the container runtime doesn't support this feature.
uid=10001 gid=0(root) groups=0(root)
done
```

Confirm what the engineer holds and what they lack:

```bash
# [mac]
kubectl $AS -n locked auth can-i patch pods --subresource=ephemeralcontainers
kubectl $AS -n locked auth can-i create pods --subresource=attach
kubectl $AS -n locked auth can-i create pods
```

```
yes
yes
no
```

#### The other two modes need their own verbs

Act V's other debug modes are different requests, so they are different permissions:

```bash
# [mac]
AS=--as=system:serviceaccount:locked:oncall
NODE=$(kubectl get nodes -o name | tail -1)
kubectl $AS debug -n locked pay --copy-to=pay-copy --image=busybox:1.36 -- true
kubectl $AS debug $NODE --image=busybox:1.36 -- true
```

```
Error from server (Forbidden): pods is forbidden: User "system:serviceaccount:locked:oncall" cannot create resource "pods" in API group "" in the namespace "locked"
Error from server (Forbidden): nodes "netlab-worker" is forbidden: User "system:serviceaccount:locked:oncall" cannot get resource "nodes" in API group "" at the cluster scope
```

(The node's name in your output is whatever your cluster calls it.) `--copy-to` creates a whole new Pod, so it needs `create pods`. Node mode needs `get` on nodes, which is cluster-scoped. Can a namespaced Role grant that?

```bash
# [mac]
kubectl create role nodes -n locked --verb=get --resource=nodes
kubectl create rolebinding nodes -n locked --role=nodes --serviceaccount=locked:oncall
kubectl $AS auth can-i get nodes
kubectl delete rolebinding,role nodes -n locked
```

```
role.rbac.authorization.k8s.io/nodes created
rolebinding.rbac.authorization.k8s.io/nodes created
Warning: resource 'nodes' is not namespace scoped

no
rolebinding.rbac.authorization.k8s.io "nodes" deleted from locked namespace
role.rbac.authorization.k8s.io "nodes" deleted from locked namespace
```

It can be written and bound, and it grants nothing, because a node belongs to no namespace. Only a ClusterRole bound with a ClusterRoleBinding can. These are the dangerous modes: a copy is a *new Pod you author*, with an image and command of your choosing, not an addition to a Pod that already passed review, and a node shell sees every Pod on the machine. The right default for most engineers is the narrow Role above.

### Guard three: say which images may be used

RBAC says *who*. It cannot say *what image*, because a Role has no predicates (Act IX 06).

Lesson 04 builds admission policies properly. Read this one for its *shape*, not its syntax. A `ValidatingAdmissionPolicy` is built into Kubernetes and needs no install, and it comes in two objects:

- the **policy** holds the rule: which write it looks at (`matchConstraints`, here an `UPDATE` of the `pods/ephemeralcontainers` subresource, which is exactly the write you are guarding) and an `expression`, a one-line test written in Common Expression Language (CEL);
- the **binding** switches it on for a place (here, the `locked` namespace) and says what to do on failure (`Deny`).

The first version of the rule is the obvious one: every ephemeral container's image must start with an approved name. First make the trap, then apply the rule. A fresh Pod gets an *unapproved* debug container while no policy exists:

```bash
# [mac]
kubectl apply -n locked -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata: {name: old}
spec:
  securityContext: {runAsNonRoot: true, runAsUser: 10001, seccompProfile: {type: RuntimeDefault}}
  containers:
  - name: old
    image: busybox:1.36
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    securityContext: {allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: {drop: ["ALL"]}}
EOF
kubectl wait -n locked --for=condition=Ready pod/old --timeout=60s
kubectl debug -n locked old --image=alpine:3.20 --target=old --profile=restricted -c first -- true
```

```
pod/old created
pod/old condition met
Targeting container "old". If you don't see processes from this container it may be because the container runtime doesn't support this feature.
```

Now apply the obvious rule. (`sleep 5` gives the API server a moment to compile the expression.)

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata: {name: debug-image-allowlist}
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
    - apiGroups: [""]
      apiVersions: ["v1"]
      operations: ["UPDATE"]
      resources: ["pods/ephemeralcontainers"]
  validations:
  - expression: >-
      object.spec.ephemeralContainers.all(c,
        c.image.startsWith("busybox:") || c.image.startsWith("nicolaka/netshoot:"))
    message: "debug containers must use an approved image"
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata: {name: debug-image-allowlist}
spec:
  policyName: debug-image-allowlist
  validationActions: ["Deny"]
  matchResources:
    namespaceSelector: {matchLabels: {kubernetes.io/metadata.name: locked}}
EOF
sleep 5
kubectl debug -n locked old --image=busybox:1.36 --target=old --profile=restricted -c second -- true
```

```
The pods "old" is invalid: : ValidatingAdmissionPolicy 'debug-image-allowlist' with binding 'debug-image-allowlist' denied request: debug containers must use an approved image
```

An *approved* image was refused. The cause is something Act V showed: **an ephemeral container can never be removed from a Pod.** The update arrives carrying *every* ephemeral container the Pod has ever had, `first` included, so a rule over the whole list is judging history. From now on no debug container, approved or not, can ever be added to `old`.

The fix is to judge only containers that are new in this update, by skipping any whose name already existed in `oldObject` (the Pod as it was before the write):

```bash
# [mac]
kubectl patch validatingadmissionpolicy debug-image-allowlist --type=json -p '[{"op":"replace","path":"/spec/validations/0/expression","value":"object.spec.ephemeralContainers.all(c, oldObject.spec.?ephemeralContainers.orValue([]).exists(o, o.name == c.name) || c.image.startsWith(\"busybox:\") || c.image.startsWith(\"nicolaka/netshoot:\"))"}]'
sleep 5
kubectl debug -n locked old --image=alpine:3.20 --target=old --profile=restricted -c third -- true
kubectl debug -n locked old --image=busybox:1.36 --target=old --profile=restricted -c fourth -- true
```

```
The pods "old" is invalid: : ValidatingAdmissionPolicy 'debug-image-allowlist' with binding 'debug-image-allowlist' denied request: debug containers must use an approved image
Targeting container "old". If you don't see processes from this container it may be because the container runtime doesn't support this feature.
```

The unapproved image is refused and the approved one is admitted, on a Pod that already carries an old container.

### Tear it down

```bash
# [mac]
kubectl delete validatingadmissionpolicybinding,validatingadmissionpolicy debug-image-allowlist
kubectl delete namespace locked open
```

> **Check yourself**
>
> 1. A Pod in a `restricted` namespace has been hit by a debug container with `--profile=general`. Name the component that refused it and the two rule families it quoted.
> 2. An engineer says "kubectl debug -i exited 0 but I got no shell." Which request did not happen, and which verb on which subresource is missing?
> 3. You gave the engineer `patch pods/ephemeralcontainers` and `create pods/attach`. Can they open a shell on the node? Why not?
> 4. `tcpdump` fails in a debug container in a `restricted` namespace and works in an ordinary one. Which capability, and what removed it?
> 5. Your image rule checks `all()` of the ephemeral containers and starts refusing approved images. What is in the list that you did not expect?

> **You understand this when you can** explain why a debug container is a write and which three guards see it; read the two RBAC errors (`patch pods/ephemeralcontainers`, `create pods/attach`) and say which step each one stops; say why `kubectl debug -i` can exit 0 without a shell; and say what a `restricted` namespace costs a debugger and which profile is the only one it admits.

**New words:** `auth can-i --subresource` · debug permissions

**Not in this lesson:** who may hold the debug Role (a break-glass tier with approval and expiry), and recording what ran in the debug container (Act X 10). Reading the rules a mesh sidecar writes into a Pod is in 09b.

**Where you are now:** the debugger is a first-class identity with its own narrow permissions, its own profile and its own image list, and you have seen each refuse in turn.

**Which raises:** the image rule broke on a case nobody expected, and so will the next one. **So how do you write, test and change a rule without finding out in production?**

---

↑ **[Act X overview](README.md)** · Prev: **[A default that refuses](03-a-default-that-refuses.md)** · Next: **[Deciding before it exists](04-deciding-before-it-exists.md)** →
