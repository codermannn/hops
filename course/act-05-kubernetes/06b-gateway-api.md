# Gateway API — who owns the front door

**Go deeper (optional).** Skip this on a first pass. The core path continues with [Network Policy](07-network-policy.md). This lesson and the next one ([06c](06c-traffic-split.md)) install three things and take longer than most.

The Ingress from the last lesson works. One address, two hostnames, TLS ended at the edge. Now picture it at work. A platform team runs that front door: its address and its certificate. A dozen application teams each want their own hostnames behind it. On Monday the `api` team asks for `api.example.test`. On Tuesday another team asks for a path. **Who edits the Ingress?**

### Why can't one Ingress be shared safely?

An Ingress holds two kinds of decision in one object:

| Part of the Ingress | Decides | Belongs to |
|---|---|---|
| `spec.tls`, `ingressClassName` | which certificate, which controller | the platform team |
| `spec.rules` | this hostname and path go to my Service | an application team |

Kubernetes decides who may edit what per kind of object, or per named object, never per field. (How those permissions are written is [Act IX 06](../act-09-identity/06-rbac-and-abac.md).) So a permission to edit an Ingress covers the whole object. That leaves two bad choices:

- application teams can also edit the certificate of the shared front door, or
- every new route is a ticket to the platform team.

Why not one Ingress per team? Then each team writes its own `tls` and class, and can claim any hostname. Nothing lets the platform team limit which names a team may use.

### The map: three objects, each pointing at the one above

The **Gateway API** does the same job as Ingress, split into three kinds of object. Each one names the one above it in a field:

```
GatewayClass  nginx      which software runs the front doors        (one per installed controller)
     ▲
     │  gatewayClassName: nginx      ← a field in the Gateway
     │
Gateway       shared     which front door: address, port, hostnames (one per front door)
     ▲
     │  parentRefs: shared           ← a field in the HTTPRoute
     │
HTTPRoute     api        which requests go to which Service         (one or more per app)
```

| Object | Lives in | Owned by | Points at, with field |
|---|---|---|---|
| `GatewayClass` | the whole cluster | whoever installs the controller | the controller, `controllerName` |
| `Gateway` | a namespace | platform team | a GatewayClass, `gatewayClassName` |
| `HTTPRoute` | a namespace | application team | a Gateway, `parentRefs` |

You list each with `kubectl get gatewayclass`, `kubectl get gateway` and `kubectl get httproute`.

**`GatewayClass` is an object; `gatewayClassName` is a field.** The GatewayClass is its own object, and you'll list it below. Inside a Gateway, `gatewayClassName: nginx` is just a field that holds that object's name. It's the same idea as `ingressClassName: nginx` in the last lesson.

**Why does a route need `parentRefs` when the class exists?** The class names the software, not the door. One class usually runs several Gateways:

| Gateway | Class | Address | Hostnames |
|---|---|---|---|
| `public` | nginx | internet-facing | `*.example.com` |
| `internal` | nginx | office only | `*.corp` |

An admin page belongs on `internal` only. "nginx" can't say that. `parentRefs: internal` does. An HTTPRoute has no class field at all: `parentRefs` is its only link.

### Both sides have to agree

If a route could attach just by naming a Gateway, any team could grab any hostname on the public door. So the link needs a yes from both ends:

1. The **route asks**: `parentRefs` names the Gateway it wants.
2. The **Gateway allows**: each listener (one port and protocol it accepts traffic on) says which routes may attach. `hostname` limits the names. `allowedRoutes` limits the namespaces.
3. The **controller checks both**. It reads the route and the Gateway, and attaches the route only if they match.
4. The **verdict** goes into the route's `.status`, as a **condition**: an entry the controller writes, with a type (`Accepted`), a status (`True` or `False`) and a one-word reason.

This is the part Ingress couldn't do. The platform team writes its limits once, in the Gateway: "routes from this namespace, for names under `*.example.test` only." After that, application teams add their own routes and ask nobody. The controller refuses a route outside the limits.

```yaml
# Platform team owns this.
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: shared
spec:
  gatewayClassName: nginx            # the GatewayClass object, by name
  listeners:
    - name: web
      protocol: HTTP
      port: 80
      hostname: "*.example.test"     # this listener only serves these names
      allowedRoutes:
        namespaces:
          from: Same                 # routes from this Gateway's namespace only (or All, or Selector)
```

```yaml
# Application team owns this, and cannot touch the listener above.
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api
spec:
  parentRefs:
    - name: shared                   # "attach me to that Gateway"
  hostnames:
    - api.example.test               # inside *.example.test, so the listener allows it
  rules:
    - matches:
        - path: { type: PathPrefix, value: / }
      backendRefs:
        - name: api-v1               # the Service to send requests to
          port: 80
```

This lesson stays on HTTP. For HTTPS, a listener names its certificate's Secret in `tls.certificateRefs`, so TLS stays in the platform team's object.

### The lab for this lesson

The Gateway API is not built into Kubernetes. Its kinds arrive as **CustomResourceDefinitions (CRDs)**: objects that teach the API server a new kind, with its schema, while the cluster runs. A controller then has to act on them. This lesson uses **nginx Gateway Fabric (NGF)**: the same nginx you put behind an Ingress last lesson, driven by a different API. NGF brings CRDs of its own, for its settings.

So there are three installs. The kind cluster from [the lab lesson](01-lab-with-kind.md) is fine:

```bash
# [mac]
# 1. The Gateway API's kinds: CRDs only, no controller.
kubectl apply -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.5.1/standard-install.yaml

# 2. NGF's own kinds, then NGF itself. The NodePort version: the default asks for a
#    LoadBalancer Service, which kind can't provide.
kubectl apply --server-side -f https://raw.githubusercontent.com/nginx/nginx-gateway-fabric/v2.6.7/deploy/crds.yaml
kubectl apply -f https://raw.githubusercontent.com/nginx/nginx-gateway-fabric/v2.6.7/deploy/nodeport/deploy.yaml
kubectl -n nginx-gateway rollout status deployment/nginx-gateway
```

Count what each install added:

```bash
# [mac]
kubectl get crd | grep -c gateway.networking
kubectl get crd | grep -c gateway.nginx.org
```

```
8
11
```

Eight Gateway API kinds, among them `gatewayclasses`, `gateways` and `httproutes`, and eleven of NGF's own.

**Why `--server-side`?** Drop it and the second apply fails:

```
The CustomResourceDefinition "nginxproxies.gateway.nginx.org" is invalid:
metadata.annotations: Too long: may not be more than 262144 bytes
```

A plain `apply` keeps a copy of the manifest on the object, in a note called `last-applied-configuration`. That CRD is about 650 KB; the note may hold 256 KB. `--server-side` keeps no copy.

You didn't write a GatewayClass. NGF's `deploy.yaml` created one called `nginx`. NGF acts on any GatewayClass whose `controllerName` is `gateway.nginx.org/nginx-gateway-controller`, the string in the output below. The `jsonpath` prints each condition in its status as `type=status reason`, one per line:

```bash
# [mac]
kubectl get gatewayclass
kubectl get gatewayclass nginx -o jsonpath='{range .status.conditions[*]}{.type}={.status} {.reason}{"\n"}{end}'
```

```
NAME    CONTROLLER                                   ACCEPTED   AGE
nginx   gateway.nginx.org/nginx-gateway-controller   True       6m31s
Accepted=True Accepted
SupportedVersion=True SupportedVersion
ResolvedRefs=True ResolvedRefs
```

These are the class's own conditions: `Accepted` here means the controller took the class. `SupportedVersion` is why the install pins `v1.5.1`: NGF v2.6.7 supports Gateway API `v1.2.1` to `v1.5.x`.

> **Image note —** NGF pulls from ghcr.io (GitHub's container registry). If your network blocks it, the first sign is `ImagePullBackOff` on `nginx-gateway-cert-generator`, a one-off setup Pod.

One backend for the route. agnhost answers `/hostname` with its Pod name:

```bash
# [mac]
kubectl create deployment api-v1 --image=registry.k8s.io/e2e-test-images/agnhost:2.53 -- /agnhost netexec --http-port=8080
kubectl expose deployment api-v1 --port=80 --target-port=8080
```

Save the Gateway manifest above as `gateway.yaml` and the HTTPRoute as `httproute.yaml`. Apply only the Gateway for now.

> **Predict first —** you are about to create exactly one object. When it settles, how many objects will exist that you did not create? Where would they be?

```bash
# [mac]
kubectl apply -f gateway.yaml
kubectl wait --for=condition=Programmed gateway/shared          # the controller built it
kubectl wait --for=create --for=condition=Available deployment/shared-nginx --timeout=120s  # wait for it to exist, then for its proxy Pod
kubectl get gateway,deploy,svc
```

```
NAME                                       CLASS   ADDRESS         PROGRAMMED   AGE
gateway.gateway.networking.k8s.io/shared   nginx   10.96.191.121   True         12s

NAME                           READY   UP-TO-DATE   AVAILABLE   AGE
deployment.apps/api-v1         1/1     1            1           72s
deployment.apps/shared-nginx   1/1     1            1           12s

NAME                   TYPE        CLUSTER-IP      EXTERNAL-IP   PORT(S)        AGE
service/api-v1         ClusterIP   10.96.143.82    <none>        80/TCP         71s
service/kubernetes     ClusterIP   10.96.0.1       <none>        443/TCP        10d
service/shared-nginx   NodePort    10.96.191.121   <none>        80:30317/TCP   12s
```

A **Deployment and a Service called `shared-nginx` have appeared**, named after your Gateway. You did not write them. NGF watched your Gateway appear and started a proxy for it. The Gateway's `ADDRESS` is the ClusterIP of `shared-nginx`.

Now four things in this lab are called nginx. Set side by side:

| Name | What and where | Made by | Job |
|---|---|---|---|
| `nginx` | GatewayClass, whole cluster | NGF's install | names the controller |
| `nginx-gateway` | Deployment, namespace `nginx-gateway` | NGF's install | the controller: watches Gateways and routes |
| `shared-nginx` | Deployment and Service, your namespace | the controller, just now | the proxy: carries the traffic |
| `ingress-nginx` | last lesson's controller | you, in 06 | gone after 06's cleanup |

Both waits are needed. `Programmed` turns `True` as soon as the controller has set things up, before the proxy Pod is running. On one run, a `port-forward` straight after it failed with `pod is not running. Current status=Pending`. `--for=create` is there because the Deployment appears seconds after `Programmed`; without it the wait failed with `not found`.

Watch an object, make the world match it: that loop is called **reconciliation**. You met it in [01d](01d-who-made-it.md), when a deleted Pod was replaced.

Now attach the route and reach it. `kubectl port-forward svc/…` opens a tunnel from a port on your Mac to one Pod behind the Service (kubectl picks it), through the API server. That is why it failed on a `Pending` Pod. `8888:80` means port 8888 on your Mac, port 80 on the Service; any free port works.

```bash
# [mac]
kubectl apply -f httproute.yaml
kubectl port-forward svc/shared-nginx 8888:80 > /dev/null &
sleep 2                                 # the tunnel needs a moment before it accepts connections
curl -s -H 'Host: api.example.test' http://127.0.0.1:8888/hostname; echo
```

```
api-v1-7b7bcd49b8-9tpmn
```

The route asked, the listener allowed it, and the request reached `api-v1`.

### Predict, then break it

Now a route that asks for a name the listener does not serve: `api.internal`, against a listener limited to `*.example.test`.

> **Predict first —** does `kubectl apply` fail? If it succeeds, what does `kubectl get httproute` show, and how would you find out whether the route is doing anything at all?

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: wrong-host
spec:
  parentRefs:
    - name: shared
  hostnames:
    - api.internal
  rules:
    - matches:
        - path: { type: PathPrefix, value: / }
      backendRefs:
        - name: api-v1
          port: 80
EOF
echo "exit $?"
kubectl get httproute
curl -s -o /dev/null -w '%{http_code}\n' -H 'Host: api.internal' http://127.0.0.1:8888/hostname
```

```
httproute.gateway.networking.k8s.io/wrong-host created
exit 0
NAME         HOSTNAMES              AGE
api          ["api.example.test"]   2s
wrong-host   ["api.internal"]       0s
404
```

**The apply succeeds**, with exit code 0. The API server only checks that the object is well formed, and it is. `kubectl get httproute` lists both routes, and nothing says one does nothing. Only `curl` notices: nginx answers `404` for `api.internal`.

### Where the refusal is written down

**In `.status`.** The controller writes there what it did, and why it refused.

```bash
# [mac]
kubectl get gateway shared                       # PROGRAMMED and ADDRESS columns
kubectl describe gateway shared | grep -i 'attached routes'
kubectl get httproute wrong-host -o jsonpath='{range .status.parents[0].conditions[*]}{.type}={.status} {.reason}{"\n"}{end}'
```

```
NAME     CLASS   ADDRESS         PROGRAMMED   AGE
shared   nginx   10.96.191.121   True         17s
    Attached Routes:  1
ResolvedRefs=True ResolvedRefs
Accepted=False NoMatchingListenerHostname
```

A route can name several Gateways, so its status keeps one entry per Gateway in `parents`; `[0]` is `shared`. Two routes point at `shared`, and the Gateway counts one. `wrong-host` has `Accepted=False`, reason `NoMatchingListenerHostname`.

Three conditions do most of the work:

| Condition | On | `True` means |
|---|---|---|
| `Programmed` | Gateway | the controller built the front door (here, `shared-nginx`) |
| `Accepted` | HTTPRoute | a Gateway agreed to the attachment |
| `ResolvedRefs` | HTTPRoute | every Service in `backendRefs` was found |

The namespace half of the agreement fails the same way. Here another team's route, in its own namespace `team-b`, asks for `shared`. A route in another namespace has to name the Gateway's namespace too:

```bash
# [mac]
kubectl create namespace team-b
kubectl apply -n team-b -f - <<'EOF'
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: other-team
spec:
  parentRefs:
    - name: shared
      namespace: default             # the Gateway lives in default, not team-b
  hostnames:
    - shop.example.test
  rules:
    - matches:
        - path: { type: PathPrefix, value: / }
      backendRefs:
        - name: shop
          port: 80
EOF
kubectl -n team-b get httproute other-team -o jsonpath='{range .status.parents[0].conditions[*]}{.type}={.status} {.reason}{"\n"}{end}'
```

```
namespace/team-b created
httproute.gateway.networking.k8s.io/other-team created
ResolvedRefs=False BackendNotFound
Accepted=False NotAllowedByListeners
```

Two refusals, one per condition. `NotAllowedByListeners`: the listener says `from: Same`, and `team-b` is not the Gateway's namespace. `BackendNotFound`: there is no `shop` Service in `team-b`. To let `team-b` in, the platform team would change `from: Same` to `All` in its own Gateway. The route can't do it.

### What if the controller is missing?

This lesson needs CRDs and a controller. Either can be missing. With no CRD, the kind does not exist. TCPRoute is a Gateway API kind the standard install leaves out:

```bash
# [mac]
kubectl get tcproute
```

```
error: the server doesn't have a resource type "tcproute"
```

With CRDs but no controller, manifests apply and nothing happens. Stop the controller and apply a Gateway called `idle`:

```bash
# [mac]
kubectl -n nginx-gateway scale deployment/nginx-gateway --replicas=0
kubectl -n nginx-gateway wait --for=delete pod -l app.kubernetes.io/name=nginx-gateway --timeout=60s
kubectl apply -f - <<'EOF'
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: idle
spec:
  gatewayClassName: nginx
  listeners:
    - name: web
      protocol: HTTP
      port: 80
EOF
sleep 20
kubectl get gateway idle
kubectl get deploy idle-nginx
```

```
NAME   CLASS   ADDRESS   PROGRAMMED   AGE
idle   nginx             Unknown      20s
Error from server (NotFound): deployments.apps "idle-nginx" not found
```

No address, `Programmed` is `Unknown`, and no proxy. Without the `wait`, the old Pod builds `idle` while shutting down. **The cluster stored your intent, and nothing acted on it.** Put the controller back; 06c needs it:

```bash
# [mac]
kubectl delete gateway idle
kubectl -n nginx-gateway scale deployment/nginx-gateway --replicas=1
kubectl -n nginx-gateway rollout status deployment/nginx-gateway
```

```
gateway.gateway.networking.k8s.io "idle" deleted from default namespace
deployment.apps/nginx-gateway scaled
Waiting for deployment "nginx-gateway" rollout to finish: 0 of 1 updated replicas are available...
deployment "nginx-gateway" successfully rolled out
```

**Cleanup.** If you're going on to [06c](06c-traffic-split.md) now, you can keep the installs and the Gateway, and delete the rest:

```bash
# [mac]
kill %1                                  # the port-forward started in the background
kubectl delete httproute --all
kubectl delete namespace team-b
kubectl delete svc api-v1
kubectl delete deployment api-v1
```

Otherwise remove the rest too, in reverse order:

```bash
# [mac]
kubectl delete gateway shared            # takes shared-nginx with it
kubectl delete --ignore-not-found -f https://raw.githubusercontent.com/nginx/nginx-gateway-fabric/v2.6.7/deploy/nodeport/deploy.yaml
kubectl delete --ignore-not-found -f https://raw.githubusercontent.com/nginx/nginx-gateway-fabric/v2.6.7/deploy/crds.yaml
kubectl delete -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.5.1/standard-install.yaml
```

Deleting the Gateway also deletes `shared-nginx`, through an ownerReference back to it ([01d](01d-who-made-it.md)). `--ignore-not-found` is there because the one-off setup Pod deletes itself when it finishes. Skip the NGF CRD line and its eleven `gateway.nginx.org` CRDs stay behind.

> **Check yourself —** two failures, both with the route and Gateway listed by `kubectl get`. In the first, `port-forward` says there is no `shared-nginx` Service. In the second, `curl` gets nginx's `404`. Which `.status` do you read in each, and what do you expect to find?

<details>
<summary>Answer</summary>

**No `shared-nginx`:** read the **Gateway**. No proxy means nothing built the front door, so expect `Programmed` not `True`. Look at the controller next. No fix to the route can help yet.

**A `404` from nginx:** the proxy exists, so the Gateway is fine. Read the **route**. Expect `Accepted=False` (hostname or namespace refused), or `ResolvedRefs=False` (a Service in `backendRefs` not found).

Always start with the object the others depend on: the Gateway first, then the route.

</details>

> **You understand this when you can** say why one Ingress can't be shared between a platform team and application teams, and draw the three Gateway API objects with the field each uses to point at the one above. Say why a route needs `parentRefs` when the class exists, and why a route that applies with exit code 0 can still be refused.

**New words:** GatewayClass · Gateway · HTTPRoute · CRD (CustomResourceDefinition) · reconciliation

**Where you are now** — Application teams can add their own routes to a shared front door, and the platform team's limits are checked by the controller, not by a person. You also know where a refusal is written: in `.status`. But your product manager's next request is one Ingress could only meet with a vendor-specific workaround: send 10% of `api` traffic to a new version. That's [06c](06c-traffic-split.md).

---

← Prev: **[Ingress — the front door](06-ingress.md)** · ↑ **[Act V overview](README.md)** · Next: **[Splitting traffic by weight](06c-traffic-split.md)** →
