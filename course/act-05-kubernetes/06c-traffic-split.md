# Splitting traffic by weight

**Go deeper (optional).** Skip this on a first pass. The core path continues with [Network Policy](07-network-policy.md). It builds on [06b](06b-gateway-api.md), which introduces the Gateway API's objects. Everything this lesson runs is repeated here.

A new version of `api` is ready. You don't trust it with everyone yet. Your product manager asks: **send 10% of the traffic for `api.example.test` to the new version, and leave the other 90% where it is.** If it misbehaves, only one request in ten hits it.

That is a canary: a new version that gets a small share of real traffic first, so a bad release hurts few users. Try to write it as an Ingress first.

### Why can't you write a canary in an Ingress?

There is no field for it. You don't have to take that on trust. `kubectl explain` prints an object's schema straight from the API server, so it's the authority. The `grep` keeps only the lines that name a field:

```bash
# [mac]
kubectl explain ingress.spec.rules.http.paths | grep -E '^  [a-zA-Z]+.<'
```

```
  backend	<IngressBackend> -required-
  path	<string>
  pathType	<string> -required-
```

One `backend` per path, and no weight. Ingress has looked like that since it reached `v1` in 2020. Its authors froze it and put new features into the Gateway API instead.

So how does anyone split traffic with an Ingress? With **annotations**. An annotation is a free-text note in an object's `metadata.annotations`. The API server stores it and does nothing with it. Only a program that looks for that exact key acts on it:

```yaml
metadata:
  annotations:
    nginx.ingress.kubernetes.io/canary: "true"
    nginx.ingress.kubernetes.io/canary-weight: "10"
```

That works on ingress-nginx, but it has three problems:

| Problem | What happens |
|---|---|
| nothing checks it | misspell `canary-weigth` and the API server stores it; you find out from your traffic graphs |
| not in the schema | `kubectl explain` has nothing to show you |
| one vendor's | only ingress-nginx reads the `nginx.ingress.kubernetes.io` prefix. On another controller, such as Traefik, the canary silently doesn't happen |

The last one is the worst. By around 2020 every controller had its own annotations for rewrites, timeouts, retries and traffic splits, so an Ingress written for one controller didn't work on another.

### The lab for this lesson

06b split the front door into three objects. Each names the one above it:

| Object | Owned by | Points up with |
|---|---|---|
| `GatewayClass` `nginx` | whoever installs the controller | `controllerName` |
| `Gateway` `shared` | platform team | `gatewayClassName: nginx` |
| `HTTPRoute` `api` | application team | `parentRefs: shared` |

You need the Gateway API's kinds (its CustomResourceDefinitions, or CRDs: the definitions that add those kinds to the API server), its controller (nginx Gateway Fabric, NGF) and the `shared` Gateway. First check whether they're still there from 06b:

```bash
# [mac]
kubectl get gateway shared
kubectl -n nginx-gateway get deploy nginx-gateway
```

If these show `PROGRAMMED True` and `1/1`, skip the next block. Here they were gone:

```
Error from server (NotFound): the server could not find the requested resource (get gateways.gateway.networking.k8s.io shared)
Error from server (NotFound): namespaces "nginx-gateway" not found
```

If you see either error, run:

```bash
# [mac]
kubectl apply -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.5.1/standard-install.yaml
# --server-side: NGF's CRDs are too big for the copy a plain apply keeps on each object (06b)
kubectl apply --server-side -f https://raw.githubusercontent.com/nginx/nginx-gateway-fabric/v2.6.7/deploy/crds.yaml
kubectl apply -f https://raw.githubusercontent.com/nginx/nginx-gateway-fabric/v2.6.7/deploy/nodeport/deploy.yaml
kubectl -n nginx-gateway rollout status deployment/nginx-gateway

kubectl apply -f - <<'EOF'
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: shared
spec:
  gatewayClassName: nginx            # the GatewayClass, by name
  listeners:
    - name: web                      # one port and protocol the Gateway accepts
      protocol: HTTP
      port: 80
      hostname: "*.example.test"     # only serves these names
      allowedRoutes:
        namespaces:
          from: Same                 # only routes from this namespace may attach
EOF
kubectl wait --for=condition=Programmed gateway/shared
kubectl wait --for=create --for=condition=Available deployment/shared-nginx --timeout=120s
```

The two `wait`s matter: the Gateway reports `Programmed` before its proxy Pod, `shared-nginx`, is running.

Now two backends to split between, the old version and the new. agnhost answers `/hostname` with its Pod name, which starts with its Deployment's name:

```bash
# [mac]
for v in v1 v2; do
  kubectl create deployment api-$v --image=registry.k8s.io/e2e-test-images/agnhost:2.53 -- /agnhost netexec --http-port=8080
  kubectl expose deployment api-$v --port=80 --target-port=8080
done
kubectl wait --for=condition=Available deployment/api-v1 deployment/api-v2
kubectl get gateway,deploy,svc
```

```
NAME                                       CLASS   ADDRESS       PROGRAMMED   AGE
gateway.gateway.networking.k8s.io/shared   nginx   10.96.36.24   True         14s

NAME                           READY   UP-TO-DATE   AVAILABLE   AGE
deployment.apps/api-v1         1/1     1            1           1s
deployment.apps/api-v2         1/1     1            1           1s
deployment.apps/shared-nginx   1/1     1            1           14s

NAME                   TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)        AGE
service/api-v1         ClusterIP   10.96.8.205    <none>        80/TCP         1s
service/api-v2         ClusterIP   10.96.240.87   <none>        80/TCP         1s
service/kubernetes     ClusterIP   10.96.0.1      <none>        443/TCP        10d
service/shared-nginx   NodePort    10.96.36.24    <none>        80:30874/TCP   14s
```

`shared-nginx` is the proxy NGF started when it saw your Gateway. It carries the traffic.

### The same request as an HTTPRoute

In the Gateway API, a route's `backendRefs` is a list, and each entry can carry a **weight**. Save this as `httproute.yaml`:

```yaml
# Application team owns this.
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api
spec:
  parentRefs:
    - name: shared                   # the Gateway above
  hostnames:
    - api.example.test
  rules:
    - matches:
        - path: { type: PathPrefix, value: / }
      backendRefs:
        - name: api-v1
          port: 80
          weight: 90                 # the field that does not exist in Ingress
        - name: api-v2
          port: 80
          weight: 10
```

Ask the API server whether `weight` is real this time:

```bash
# [mac]
kubectl explain httproute.spec.rules.backendRefs.weight
```

```
GROUP:      gateway.networking.k8s.io
KIND:       HTTPRoute
VERSION:    v1

FIELD: weight <integer>


DESCRIPTION:
    Weight specifies the proportion of requests forwarded to the referenced
    backend. This is computed as weight/(sum of all weights in this
    BackendRefs list). For non-zero values, there may be some epsilon from
    the exact proportion defined here depending on the precision an
    implementation supports. Weight is not a percentage and the sum of
    weights does not need to equal 100.
    
    If only one backend is specified and it has a weight greater than 0, 100%
    of the traffic is forwarded to that backend. If weight is set to 0, no
    traffic should be forwarded for this entry. If unspecified, weight
    defaults to 1.
    
    Support for this field varies based on the context where used.
```

It answers. Keep two of its sentences for later: "Weight is not a percentage", and "If unspecified, weight defaults to 1". The last line is about other route kinds: for HTTPRoute, `weight` is in the core conformance tests, which every conformant controller must pass.

### Break it: misspell the field

First the annotation. The API server treats annotations the same on every kind of object, so a Service shows it without ingress-nginx:

```bash
# [mac]
kubectl annotate svc api-v1 nginx.ingress.kubernetes.io/canary-weigth=10
kubectl annotate svc api-v1 nginx.ingress.kubernetes.io/canary-weigth-     # the trailing - removes it
```

```
service/api-v1 annotated
service/api-v1 annotated
```

The misspelling was stored without a word.

> **Predict first —** what happens to `weigth: 10` in a route?

The `sed` misspells the second weight on its way to `kubectl`, so your file stays correct:

```bash
# [mac]
sed 's/weight: 10/weigth: 10/' httproute.yaml | kubectl apply -f -
echo "exit $?"
```

```
Error from server (BadRequest): error when creating "STDIN": HTTPRoute in version "v1" cannot be handled as a HTTPRoute: strict decoding error: unknown field "spec.rules[0].backendRefs[1].weigth"
exit 1
```

Refused, with the exact field named. Here are the three problems again:

| Problem | Annotation | `weight` field |
|---|---|---|
| nothing checks it | stored as written | a misspelling is refused |
| not in the schema | `explain` shows nothing | `explain` documents it |
| one vendor's | ingress-nginx only | part of `gateway.networking.k8s.io`, read by every conformant controller |

One caveat on the first row. As in [01c](01c-whats-in-the-cluster.md), only kubectl asks for the strict check. With `--validate=warn`, the API server drops the field and only warns:

```bash
# [mac]
sed 's/weight: 10/weigth: 10/' httproute.yaml | kubectl apply --validate=warn -f -
kubectl get httproute api -o jsonpath='{.spec.rules[0].backendRefs}'; echo
kubectl delete httproute api
```

```
Warning: unknown field "spec.rules[0].backendRefs[1].weigth"
httproute.gateway.networking.k8s.io/api created
[{"group":"","kind":"Service","name":"api-v1","port":80,"weight":90},{"group":"","kind":"Service","name":"api-v2","port":80,"weight":1}]
httproute.gateway.networking.k8s.io "api" deleted from default namespace
```

`weigth` is gone, and `api-v2` got the default weight `1`: one request in 91. The API server also filled in `group` and `kind`; an empty group means the core API, where Services live.

### Watch the weights split traffic

Apply the real route and open a tunnel to the proxy. `kubectl port-forward svc/…` connects a port on your Mac to one Pod behind the Service (kubectl picks it), through the API server. `8888:80` means port 8888 on your Mac, port 80 on `shared-nginx`; any free port works.

```bash
# [mac]
kubectl apply -f httproute.yaml
kubectl port-forward svc/shared-nginx 8888:80 > /dev/null &
sleep 2                                 # the tunnel needs a moment before it accepts connections
curl -s -H 'Host: api.example.test' http://127.0.0.1:8888/hostname; echo
```

```
api-v1-7b7bcd49b8-mfmd5
```

One request can't show a split.

> **Predict first —** with weights 90 and 10, how many of 100 requests reach `api-v2`? And with weights 9 and 1?

The `sed` trims each Pod name down to its Deployment's name, so `uniq -c` can count them:

```bash
# [mac]
for i in $(seq 100); do
  curl -s -H 'Host: api.example.test' http://127.0.0.1:8888/hostname; echo
done | sed 's/-[a-z0-9]*-[a-z0-9]*$//' | sort | uniq -c
```

```
  87 api-v1
  13 api-v2
```

Roughly ninety to ten, with the noise you'd expect from a hundred samples. Now apply 9 and 1 instead. The `sed` changes both numbers on the way in. The `sleep` gives nginx a moment to load the new weights:

```bash
# [mac]
sed -e 's/weight: 90/weight: 9/' -e 's/weight: 10/weight: 1/' httproute.yaml | kubectl apply -f -
sleep 3
for i in $(seq 100); do
  curl -s -H 'Host: api.example.test' http://127.0.0.1:8888/hostname; echo
done | sed 's/-[a-z0-9]*-[a-z0-9]*$//' | sort | uniq -c
```

```
httproute.gateway.networking.k8s.io/api configured
  94 api-v1
   6 api-v2
```

The same split. **These are weights, not percentages.** The controller adds them up and gives each backend its weight divided by the total: 9 of 10, just like 90 of 100.

Here is where all of this sits next to Ingress:

<!-- figure -->

```
   INGRESS                              GATEWAY API
   one object, one owner                three objects, three owners

   ┌───────────────────────┐            ┌──────────────┐  whole cluster
   │ Ingress               │            │ GatewayClass │  "which controller"
   │  tls:      (platform) │            └──────┬───────┘
   │  rules:    (app team) │                   │ gatewayClassName
   │                       │            ┌──────┴───────┐  platform team
   │  annotations:         │            │ Gateway      │  address, port, TLS
   │   nginx.ingress...    │            │  listeners:  │  allowedRoutes ──┐
   │   traefik.ingress...  │            └──────┬───────┘                 │
   │   ^ one vendor's,     │                   │ parentRefs         both agree
   │     unchecked,        │            ┌──────┴───────┐  app team        │
   │     not in the schema │            │ HTTPRoute    │ ◄────────────────┘
   └───────────────────────┘            │  weight: 90  │  a real, checked
                                        │  weight: 10  │  field every
   one permission covers it all         └──────────────┘  controller reads
```

**Cleanup**, in reverse order:

```bash
# [mac]
kill %1                                  # the port-forward started in the background
kubectl delete httproute --all
kubectl delete gateway shared            # takes shared-nginx with it, through its ownerReference
kubectl delete svc api-v1 api-v2
kubectl delete deployment api-v1 api-v2
# --ignore-not-found: NGF's one-off setup Pod has already deleted itself
kubectl delete --ignore-not-found -f https://raw.githubusercontent.com/nginx/nginx-gateway-fabric/v2.6.7/deploy/nodeport/deploy.yaml
kubectl delete --ignore-not-found -f https://raw.githubusercontent.com/nginx/nginx-gateway-fabric/v2.6.7/deploy/crds.yaml
kubectl delete -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.5.1/standard-install.yaml
```

> **Check yourself —** a teammate writes `weight: 10` on `api-v2` and leaves `api-v1` with no `weight` line at all. They expect 10% on the new version. Roughly how many of 100 requests reach `api-v2`, and why?

<details>
<summary>Answer</summary>

About 91. `explain` said a missing weight defaults to `1`, and the API server writes that `1` into the stored object. To see it, run this before the cleanup (the `sed` deletes the `weight: 90` line), then count again with the loop above:

```bash
# [mac]
sed '/weight: 90/d' httproute.yaml | kubectl apply -f -
kubectl get httproute api -o jsonpath='{.spec.rules[0].backendRefs}'; echo
```

```
httproute.gateway.networking.k8s.io/api created
[{"group":"","kind":"Service","name":"api-v1","port":80,"weight":1},{"group":"","kind":"Service","name":"api-v2","port":80,"weight":10}]
```

```
   9 api-v1
  91 api-v2
```

The weights are 1 and 10, and the total is 11, so `api-v2` gets 10 of every 11 requests. The new version takes almost all the traffic, the opposite of a canary. Give every backend an explicit weight.

</details>

> **You understand this when you can** show with `kubectl explain` that an Ingress path has one backend and no weight, and name three things an annotation lacks that a field has. Write an HTTPRoute that sends about 10% to a new version, and say why weights 90 and 10 and weights 9 and 1 give the same split.

**New words:** canary · annotation · weight

**Where you are now** — Traffic gets in by name, through a front door the platform team owns, and an application team can split it between versions with a field every controller reads. But once it's in, any Pod can still reach any other Pod, in any namespace: lesson 03b's flat network. What if only a frontend should be allowed to call `api`? That's a firewall rule written as an object, a NetworkPolicy, and the same question comes back: is anything on the node actually enforcing it?

---

← Prev: **[Gateway API — who owns the front door](06b-gateway-api.md)** · ↑ **[Act V overview](README.md)** · Next: **[Network Policy](07-network-policy.md)** →
