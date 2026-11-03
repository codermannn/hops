# Every built-in kind

A fresh cluster knows 67 kinds of object ([lesson 01c](01c-whats-in-the-cluster.md) counted them). This page gives each one a line, so that any name you meet has a place. It's for looking up, not for reading through.

```bash
# [mac]
kubectl api-resources      # every kind, with its API group and whether it lives in a namespace
kubectl explain <kind>     # what one kind is, in the API server's own words
```

The kinds are grouped by what they're for. The API group, the part of `apiVersion` before the `/`, is in brackets. The oldest kinds have no group. "Not in this course" means the course never uses that kind.

Two things make the count a little odd:

- **Event appears twice**, as `v1` and as `events.k8s.io/v1`. They're the same objects, served at two API versions.
- **Some kinds are questions, not records.** You send one with `POST`, the answer comes back in its `status`, and nothing is stored. These are the `…Review` kinds and Binding.

### Running your programs

| Kind | What it's for | Taught in |
|---|---|---|
| Pod | one or more containers sharing one network namespace | [Act V 02](02-pod-networking.md) |
| Deployment (`apps`) | keeps N copies of a Pod running, and rolls out new versions | [01b](01b-desired-state.md), [Act VII 01](../act-07-workloads/01-pod-to-deployment.md) |
| ReplicaSet (`apps`) | the N copies of one template, owned by a Deployment | [01d](01d-who-made-it.md) |
| StatefulSet (`apps`) | Pods with fixed names and their own disks, such as databases | [Act VII 07](../act-07-workloads/07-the-other-workload-kinds.md) |
| DaemonSet (`apps`) | one Pod on every node | [01](01-lab-with-kind.md), [Act VII 07](../act-07-workloads/07-the-other-workload-kinds.md) |
| Job (`batch`) | Pods that run once and finish | [Act VII 07](../act-07-workloads/07-the-other-workload-kinds.md) |
| CronJob (`batch`) | a Job on a timetable | [Act VII 07](../act-07-workloads/07-the-other-workload-kinds.md) |
| HorizontalPodAutoscaler (`autoscaling`) | changes a Deployment's replica count with the load | [Act VII 10](../act-07-workloads/10-choosing-the-number.md) |
| ControllerRevision (`apps`) | a saved copy of a StatefulSet's or DaemonSet's template, for rollback | not in this course |
| PodTemplate | a stored Pod template on its own; rarely used directly | not in this course |
| ReplicationController | the old version of ReplicaSet; don't use it | not in this course |

### Finding and reaching them

| Kind | What it's for | Taught in |
|---|---|---|
| Service | one steady address for a changing set of Pods | [04](04-services.md) |
| EndpointSlice (`discovery.k8s.io`) | the list of Pod addresses behind a Service | [04](04-services.md) |
| Endpoints | the old, single-list version of EndpointSlice | not in this course |
| Ingress (`networking.k8s.io`) | routes web requests by host name and path | [06](06-ingress.md) |
| IngressClass (`networking.k8s.io`) | which controller handles an Ingress (`ingressClassName: nginx`) | [06](06-ingress.md) |
| NetworkPolicy (`networking.k8s.io`) | which Pods may talk to which | [07](07-network-policy.md) |
| ServiceCIDR (`networking.k8s.io`) | the range that Service addresses come from | not in this course |
| IPAddress (`networking.k8s.io`) | one Service address that has been handed out | not in this course |

### Settings and storage

| Kind | What it's for | Taught in |
|---|---|---|
| ConfigMap | settings handed to Pods | [Act VII 05](../act-07-workloads/05-configuration.md) |
| Secret | passwords, keys and certificates handed to Pods | [06](06-ingress.md), [Act VII 05](../act-07-workloads/05-configuration.md) |
| PersistentVolumeClaim | a Pod's request for a disk | [Act VII 06](../act-07-workloads/06-storage.md) |
| PersistentVolume | a disk that can satisfy a claim | [Act VII 06](../act-07-workloads/06-storage.md) |
| StorageClass (`storage.k8s.io`) | how to make a new disk when a claim asks | [Act VII 06](../act-07-workloads/06-storage.md) |
| VolumeAttachment (`storage.k8s.io`) | a record that a disk is attached to a node | not in this course |
| VolumeAttributesClass (`storage.k8s.io`) | a disk's performance settings, changeable later | not in this course |
| CSIDriver, CSINode, CSIStorageCapacity (`storage.k8s.io`) | the storage plugins installed, which nodes have them, and how much room is left | not in this course |

### Who may do what

| Kind | What it's for | Taught in |
|---|---|---|
| ServiceAccount | the identity a Pod runs as | [Act IX 01](../act-09-identity/01-authn-vs-authz.md) |
| Role, RoleBinding (`rbac.authorization.k8s.io`) | permissions in one namespace, and who gets them | [Act IX 06](../act-09-identity/06-rbac-and-abac.md) |
| ClusterRole, ClusterRoleBinding (`rbac.authorization.k8s.io`) | the same, for the whole cluster | [Act IX 06](../act-09-identity/06-rbac-and-abac.md) |
| CertificateSigningRequest (`certificates.k8s.io`) | a request for the cluster's own authority to sign a certificate | [Act VI 04](../act-06-control-plane/04-the-clusters-own-pki.md) |
| TokenReview (`authentication.k8s.io`) | a question: "is this token valid, and whose is it?" | not in this course |
| SelfSubjectReview (`authentication.k8s.io`) | a question: "who am I?" (`kubectl auth whoami`) | not in this course |
| SubjectAccessReview (`authorization.k8s.io`) | a question: "may this user do this?" | [Act X 07](../act-10-cluster-security/07-the-doors-left-open.md) |
| SelfSubjectAccessReview, LocalSubjectAccessReview, SelfSubjectRulesReview (`authorization.k8s.io`) | the same question about yourself (`kubectl auth can-i`), about one namespace, or as a list of everything you may do | not in this course |

### Checking objects before they're stored

| Kind | What it's for | Taught in |
|---|---|---|
| ValidatingWebhookConfiguration (`admissionregistration.k8s.io`) | "call this program to approve or refuse an object" | [06](06-ingress.md), [Act X 04](../act-10-cluster-security/04-deciding-before-it-exists.md) |
| MutatingWebhookConfiguration (`admissionregistration.k8s.io`) | "call this program to change an object before it's stored" | [Act X 04](../act-10-cluster-security/04-deciding-before-it-exists.md) |
| ValidatingAdmissionPolicy, and its Binding (`admissionregistration.k8s.io`) | an approve-or-refuse rule run inside the API server, with no webhook | [Act X 04](../act-10-cluster-security/04-deciding-before-it-exists.md) |
| MutatingAdmissionPolicy, and its Binding (`admissionregistration.k8s.io`) | a rule that changes objects, run inside the API server | not in this course |
| LimitRange | default and maximum CPU and memory for each Pod in a namespace | [Act X 04](../act-10-cluster-security/04-deciding-before-it-exists.md) |
| ResourceQuota | a cap on a whole namespace's total use | not in this course |

### Placing Pods on nodes

| Kind | What it's for | Taught in |
|---|---|---|
| Node | one machine of the cluster (here, a Docker container) | [01](01-lab-with-kind.md) |
| Binding | a question: what the scheduler sends to place a Pod on a node | not in this course |
| PriorityClass (`scheduling.k8s.io`) | which Pods are placed first, and which may push others out | not in this course |
| PodDisruptionBudget (`policy`) | how many of an app's Pods may be down at once during maintenance | [Act VI 07](../act-06-control-plane/07-node-maintenance.md) |
| RuntimeClass (`node.k8s.io`) | runs a Pod with a different container runtime, such as a sandboxed one | [Act X 02](../act-10-cluster-security/02-the-kernel-says-no.md) |
| DeviceClass, ResourceClaim, ResourceClaimTemplate, ResourceSlice (`resource.k8s.io`) | requesting special hardware, such as graphics cards, for a Pod | not in this course |

### The cluster's own machinery

| Kind | What it's for | Taught in |
|---|---|---|
| Namespace | a folder for objects | [01a](01a-talking-to-the-cluster.md) |
| Event (`v1` and `events.k8s.io`) | a log line about what happened to an object | [01b](01b-desired-state.md) |
| Lease (`coordination.k8s.io`) | a holder's claim, renewed on a timer: node heartbeats, and which copy of a program is in charge | [01c](01c-whats-in-the-cluster.md) |
| CustomResourceDefinition (`apiextensions.k8s.io`) | adds a new kind, with its schema | [06b](06b-gateway-api.md), [Act VII 09](../act-07-workloads/09-adding-a-kind.md) |
| APIService (`apiregistration.k8s.io`) | tells the API server which program serves an API group | [Act XI 03](../act-11-observability/03-a-number-a-process-keeps.md) |
| FlowSchema, PriorityLevelConfiguration (`flowcontrol.apiserver.k8s.io`) | how the API server shares its time between callers when it's busy | not in this course |
| ComponentStatus | an old health check for the control plane; replaced, don't rely on it | not in this course |

Installing things adds kinds of their own: Gateway and HTTPRoute arrive in [06b](06b-gateway-api.md). They are CustomResourceDefinitions, so they show up in `kubectl get crd`, and none of the built-in kinds above do.

---

↑ **[Act V overview](README.md)** · Back to **[What's in the cluster](01c-whats-in-the-cluster.md)**
