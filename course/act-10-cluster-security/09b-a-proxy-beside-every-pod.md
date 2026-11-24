# A proxy beside every Pod

Security asks for two things about every call between your services. It must be **encrypted**, and the receiver must know **which workload sent it**, not just which IP. They also say you may not change a line of application code.

A **service mesh** is a proxy beside every Pod, all controlled from one place, that encrypts and identifies the traffic between them. Act X lesson 09 gave you that in one table row and never ran one. Act IV lesson 03e said something stronger: *you have just built a service mesh*, because a transparent proxy plus a `REDIRECT` rule is all a mesh is.

This lesson installs one, and checks that claim against the real thing. The mesh is Istio, chosen because it is the most widely run; others differ in detail and use the same mechanism. The lesson is optional, and it goes beyond what the Kubernetes certification exams ask.

The path every request takes, which the rest of the lesson verifies a step at a time:

```
  app ──REDIRECT──▶ client's proxy ══ mutual TLS ══▶ server's proxy ──▶ server app
        port 15001     (Envoy)                         port 15006        port 80
```

> **Predict first —** commit to an answer for each.
> **(a)** You label a namespace so that Pods in it get a proxy, then create a Pod. What does `kubectl get pods` show for it?
> **(b)** The app listens on port 80 and has not changed. How does a packet addressed to port 80 reach the *proxy* instead? Name the mechanism from 03e.
> **(c)** A client in a namespace *without* a proxy calls the meshed app. Allowed, or refused?
> **(d)** You then turn encryption to "required". Same client: allowed, or refused? And what does the refusal look like?

### The bench

You need a **kind** cluster you administer (`netlab` from Act V is fine; a step below enters a node with `docker exec`), `helm`, and `curl`. Start from a cluster without leftover policy from earlier lessons: no namespace labelled `enforce=restricted`, and no default-deny `NetworkPolicy`, in the namespaces you use. The mesh is [Istio](https://istio.io), pinned to 1.31.2. Its release tarball carries its Helm charts. The command below is for an Apple-silicon Mac; pick the tarball for your machine on the [release page](https://github.com/istio/istio/releases/tag/1.31.2).

```bash
# [mac]
curl -sL https://github.com/istio/istio/releases/download/1.31.2/istio-1.31.2-osx-arm64.tar.gz | tar xz
kubectl create namespace istio-system
helm install istio-base istio-1.31.2/manifests/charts/base -n istio-system --wait
helm install istiod istio-1.31.2/manifests/charts/istio-control/istio-discovery -n istio-system \
  --set pilot.resources.requests.memory=256Mi --wait
helm list -n istio-system
```

```
NAME      	NAMESPACE   	REVISION	UPDATED                              	STATUS  	CHART        	APP VERSION
istio-base	istio-system	1       	2026-11-05 15:42:03.033809 +1100 AEDT	deployed	base-1.31.2  	1.31.2     
istiod    	istio-system	1       	2026-11-05 15:42:04.078328 +1100 AEDT	deployed	istiod-1.31.2	1.31.2     
```

`istio-base` is the CRDs (Act V's "adding a kind"). `istiod` is the control plane, a single Deployment. The `--set` lowers the memory it *requests* so it schedules on a small lab. Nothing else is installed, and nothing has changed for any workload yet.

Now an app, in a namespace that has the injection label, plus a client in the same namespace:

```bash
# [mac]
kubectl create namespace shop
kubectl label namespace shop istio-injection=enabled
kubectl apply -n shop -f - <<'EOF'
apiVersion: apps/v1
kind: Deployment
metadata: {name: web}
spec:
  replicas: 1
  selector: {matchLabels: {app: web}}
  template:
    metadata: {labels: {app: web}}
    spec:
      containers:
      - name: web
        image: nginx:1.27-alpine
        ports: [{containerPort: 80}]
---
apiVersion: v1
kind: Service
metadata: {name: web}
spec:
  selector: {app: web}
  ports: [{port: 80, name: http}]
---
apiVersion: v1
kind: Pod
metadata: {name: client, labels: {app: client}}
spec:
  containers:
  - name: client
    image: nicolaka/netshoot
    command: ["sleep", "86400"]
EOF
kubectl wait -n shop --for=condition=Ready pod --all --timeout=120s
kubectl get pods -n shop
```

```
NAME                   READY   STATUS    RESTARTS   AGE
client                 2/2     Running   0          4s
web-5dcf5c46bf-c5fsh   2/2     Running   0          4s
```

The manifests have one container each, and the Pods report **2/2**. That is the answer to (a), and nobody wrote it. Act X lesson 04 showed that a *mutating* admission step rewrites Pods on the way in. `istiod` registered one when it was installed, and it reads the label you put on the namespace:

```bash
# [mac]
kubectl get mutatingwebhookconfiguration
kubectl get mutatingwebhookconfiguration istio-sidecar-injector \
  -o jsonpath='{.webhooks[?(@.name=="namespace.sidecar-injector.istio.io")].namespaceSelector}{"\n"}'
```

```
NAME                     WEBHOOKS   AGE
istio-sidecar-injector   4          6m53s
{"matchExpressions":[{"key":"istio-injection","operator":"In","values":["enabled"]}]}
```

A Pod created in any namespace carrying `istio-injection=enabled` is sent to `istiod` first, and comes back changed. Ask the Pod what it now contains:

```bash
# [mac]
kubectl get pod -n shop -l app=web -o jsonpath='{range .items[0].spec.initContainers[*]}{.name}{"\t"}restartPolicy={.restartPolicy}{"\n"}{end}containers: {.items[0].spec.containers[*].name}{"\n"}'
```

```
istio-init	restartPolicy=
istio-proxy	restartPolicy=Always
containers: web
```

Two things were added, and both are in `initContainers`. A **sidecar** is a second container that runs beside the app. `istio-init` runs once and exits (an empty `restartPolicy` means "not set", the ordinary init container). `istio-proxy` is the sidecar, declared as an init container with `restartPolicy: Always`, so it starts before the app and keeps running. `READY 2/2` counts it. (Lesson 09c is about why that matters.) The proxy is Envoy, a general-purpose programmable proxy, and `istiod` is what tells it what to do.

### Who sends the packets to the proxy?

The app did not change, and it still dials port 80. So something else sends its traffic to the proxy. Look at what `istio-init` was asked to do:

```bash
# [mac]
kubectl get pod -n shop -l app=web -o jsonpath='{.items[0].spec.initContainers[0].args}{"\n"}'
```

```
["istio-iptables","-p","15001","-z","15006","-u","1337","-m","REDIRECT","-i","*","-x","","-b","*","-d","15090,15021,15020","--log_output_level=default:info"]
```

`-m REDIRECT`: the mode is the one from 03e. (`-i "*"` and `-b "*"` mean "all outbound ranges" and "all inbound ports"; `-d` lists ports to leave alone.) The numbers are look-alikes, so here they are in one place:

| Number | What it is |
|---|---|
| 15001 | the proxy's outbound listener: where the app's outgoing traffic is sent |
| 15006 | the proxy's inbound listener: where traffic arriving at the Pod is sent |
| 15008, 15090, 15021, 15020 | ports the proxy itself serves (tunnel, metrics, health, agent), so they are never redirected |
| 1337 | the user and group the proxy runs as, which is how the rules recognise its own traffic |

Read the rules it wrote, in the Pod's own network namespace. On a kind cluster each node is a container, so enter the Pod's namespace from the node:

```bash
# [mac]
NODE=$(kubectl get pod -n shop -l app=web -o jsonpath='{.items[0].spec.nodeName}')
PID=$(docker exec $NODE sh -c 'crictl pods --name web --state ready -q | head -1 | xargs -I{} crictl inspectp -o go-template --template "{{.info.pid}}" {}')
docker exec $NODE nsenter -t $PID -n iptables-save -t nat | grep -e '^-A'
```

```
-A PREROUTING -p tcp -j ISTIO_INBOUND
-A OUTPUT -j ISTIO_OUTPUT
-A ISTIO_INBOUND -p tcp -m tcp --dport 15008 -j RETURN
-A ISTIO_INBOUND -p tcp -m tcp --dport 15090 -j RETURN
-A ISTIO_INBOUND -p tcp -m tcp --dport 15021 -j RETURN
-A ISTIO_INBOUND -p tcp -m tcp --dport 15020 -j RETURN
-A ISTIO_INBOUND -p tcp -j ISTIO_IN_REDIRECT
-A ISTIO_IN_REDIRECT -p tcp -j REDIRECT --to-ports 15006
-A ISTIO_OUTPUT -s 127.0.0.6/32 -o lo -j RETURN
-A ISTIO_OUTPUT ! -d 127.0.0.1/32 -o lo -p tcp -m tcp ! --dport 15008 -m owner --uid-owner 1337 -j ISTIO_IN_REDIRECT
-A ISTIO_OUTPUT -o lo -m owner ! --uid-owner 1337 -j RETURN
-A ISTIO_OUTPUT -m owner --uid-owner 1337 -j RETURN
-A ISTIO_OUTPUT ! -d 127.0.0.1/32 -o lo -p tcp -m tcp ! --dport 15008 -m owner --gid-owner 1337 -j ISTIO_IN_REDIRECT
-A ISTIO_OUTPUT -o lo -m owner ! --gid-owner 1337 -j RETURN
-A ISTIO_OUTPUT -m owner --gid-owner 1337 -j RETURN
-A ISTIO_OUTPUT -d 127.0.0.1/32 -j RETURN
-A ISTIO_OUTPUT -j ISTIO_REDIRECT
-A ISTIO_REDIRECT -p tcp -j REDIRECT --to-ports 15001
```

This is 03e's `REDIRECT` rule, with 03b's jump-table structure around it and a list of exemptions written as `RETURN`s.

- **Inbound** (`ISTIO_INBOUND`): every TCP packet arriving at the Pod goes to port 15006, except the four ports the proxy serves itself.
- **Outbound** (`ISTIO_OUTPUT`): everything the app sends is redirected to 15001, **except** what the proxy sends. The `--uid-owner 1337` and `--gid-owner 1337` `RETURN`s leave the proxy's own traffic alone, because otherwise its outbound connection would be redirected back to itself. `-d 127.0.0.1 -j RETURN` leaves loopback alone.
- The `127.0.0.6` and `-o lo` rules handle the last hop. After the server's proxy has checked a request, it hands it to the app over loopback from the address `127.0.0.6`, and these rules let that through without a second redirect. You can see the result in the app's own log: nginx records every client as `127.0.0.6 - - ... "GET / HTTP/1.1" 200`, because to the app, the proxy *is* the client. (Check with `kubectl logs -n shop deploy/web -c web`.)

That answers (b). The mechanism is `REDIRECT`, written by an init container that holds `NET_ADMIN` and `NET_RAW`. That init container is the part that needs privilege, and lesson 03's `restricted` level refuses it. Label a namespace for both injection and `enforce=restricted`, and a compliant Pod is rejected:

```bash
# [mac]
kubectl create namespace rtest
kubectl label namespace rtest istio-injection=enabled pod-security.kubernetes.io/enforce=restricted
kubectl run r1 -n rtest --image=busybox:1.36 --overrides='{"spec":{"securityContext":{"runAsNonRoot":true,"runAsUser":10001,"seccompProfile":{"type":"RuntimeDefault"}},"containers":[{"name":"r1","image":"busybox:1.36","command":["sleep","60"],"securityContext":{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]}}}]}}'
kubectl delete namespace rtest
```

```
Error from server (Forbidden): pods "r1" is forbidden: violates PodSecurity "restricted:latest": unrestricted capabilities (container "istio-init" must not include "NET_ADMIN", "NET_RAW" in securityContext.capabilities.add), runAsNonRoot != true (container "istio-init" must not set securityContext.runAsNonRoot=false), runAsUser=0 (container "istio-init" must not set runAsUser=0)
```

(The Pod there was written to pass `restricted`. The refusal names only the container Istio added.) Istio ships a CNI plugin that does this job from the node instead; that route is not run here.

### What the proxy does with the traffic

A request from the meshed client to the Service:

```bash
# [mac]
kubectl exec -n shop client -c client -- curl -s -o /dev/null -D - http://web.shop | grep -i '^server'
kubectl exec -n shop client -c client -- getent hosts web.shop
kubectl exec -n shop client -c istio-proxy -- pilot-agent request GET clusters 2>/dev/null \
  | grep 'outbound|80||web.shop' | grep -E 'cx_active|health_flags'
kubectl get pod -n shop -l app=web -o jsonpath='web pod IP: {.items[0].status.podIP}{"\n"}'
kubectl get svc -n shop web -o jsonpath='web ClusterIP: {.spec.clusterIP}{"\n"}'
```

```
server: envoy
10.96.155.30      web.shop.svc.cluster.local web.shop.svc.cluster.local web.shop
outbound|80||web.shop.svc.cluster.local::10.244.1.67:80::cx_active::1
outbound|80||web.shop.svc.cluster.local::10.244.1.67:80::health_flags::healthy
web pod IP: 10.244.1.67
web ClusterIP: 10.96.155.30
```

Four things are visible. The reply says `server: envoy`: it came through the proxy, not straight from nginx. The name `web.shop` resolves to the ClusterIP `10.96.155.30`, so that is what the client's app dialled. The proxy's `outbound|80||web.shop…` entry is its *cluster*, Envoy's word for "a named set of endpoints", and it lists one endpoint, the Pod IP `10.244.1.67`, with `cx_active` (open connections) 1 and `healthy`. Put together: the ClusterIP is nowhere in the proxy's list, so the proxy chose a Pod itself and connected to it. [Act V lesson 04](../act-05-kubernetes/04-services.md) had kube-proxy do that choosing. In a mesh the choosing moves into the proxy, which is what makes retries, splits and per-request metrics possible (lesson 09d).

### Identity: the part the redirect was for

Every request the proxy handles is counted in a metric called `istio_requests_total`, labelled with *who* sent it. The raw line is very long, so the `sed` keeps three fields: the sender's identity, the security mode of the connection, and the count. Read the counters on `web`'s proxy:

```bash
# [mac]
kubectl exec -n shop deploy/web -c istio-proxy -- pilot-agent request GET stats 2>/dev/null \
  | grep '^istiocustom.istio_requests_total' \
  | sed -E 's/.*source_principal\.(spiffe:[^ ]*)\.source_app.*connection_security_policy\.([a-z_]+): ([0-9]+)$/\1  \2  \3/'
```

```
spiffe://cluster.local/ns/shop/sa/default  mutual_tls  2
```

(The count is the number of requests `client` has sent so far; yours depends on how many you made, and mine had made two.) The sender is not an IP. It is `spiffe://cluster.local/ns/shop/sa/default`: a **SPIFFE identity** built from the namespace and the ServiceAccount the client's Pod runs as, and certified by a certificate that `istiod` issued to that proxy. This is Act IX's ServiceAccount used as a TLS client identity, and Act VIII's mutual TLS with the certificate handling done for you. The security policy for the call is `mutual_tls`: both ends proved who they are.

### Mutual TLS, optional and then required

Now the unmeshed client, which answers (c). Make one in a namespace with no label, and call `web` from it:

```bash
# [mac]
kubectl create namespace plain
kubectl run probe -n plain --image=nicolaka/netshoot -- sleep 86400
kubectl wait -n plain --for=condition=Ready pod/probe --timeout=60s
kubectl exec -n plain probe -- curl -s -o /dev/null -w "%{http_code}\n" http://web.shop
kubectl exec -n shop deploy/web -c istio-proxy -- pilot-agent request GET stats 2>/dev/null \
  | grep '^istiocustom.istio_requests_total' \
  | sed -E 's/.*source_principal\.(spiffe:[^ ]*)\.source_app.*connection_security_policy\.([a-z_]+): ([0-9]+)$/\1  \2  \3/; s/.*source_principal\.unknown.*connection_security_policy\.([a-z_]+): ([0-9]+)$/unknown  \1  \2/'
```

```
200
spiffe://cluster.local/ns/shop/sa/default  mutual_tls  2
unknown  none  1
```

It works, and the counter records it as `unknown`, security `none`. By default a mesh is **permissive**: `web`'s proxy accepts both encrypted calls and plain ones, so a mesh can be adopted one workload at a time. Ask the cluster for a `PeerAuthentication`, the object that sets this policy:

```bash
# [mac]
kubectl get peerauthentication -A
```

```
No resources found
```

There is none. Permissive is what you get when nobody says otherwise. A "mesh" in this mode encrypts what it can, and nothing stops the plain call.

To require encryption, say so:

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata: {name: default, namespace: shop}
spec: {mtls: {mode: STRICT}}
EOF
sleep 5
kubectl exec -n plain probe -- curl -s -o /dev/null -w "%{http_code}\n" -m 5 http://web.shop; echo "curl exit: $?"
kubectl exec -n shop client -c client -- curl -s -o /dev/null -w "%{http_code}\n" -m 5 http://web.shop
```

```
000
command terminated with exit code 56
curl exit: 56
200
```

That answers (d). The unmeshed client gets no HTTP status at all (`000`) and curl exit code 56, a reset connection. The meshed client's `200` is the last line. It is unaffected, because *its* proxy does the handshake for it. (`sleep 5` gives `istiod` a moment to push the new policy to the proxies.)

The refusal happens in `web`'s proxy, before the app is involved. Count the lines in nginx's log around a refused call:

```bash
# [mac]
kubectl logs -n shop deploy/web -c web | wc -l
kubectl exec -n plain probe -- curl -s -o /dev/null -m 5 http://web.shop
kubectl logs -n shop deploy/web -c web | wc -l
```

```
      35
command terminated with exit code 56
      35
```

The count does not move: nginx never saw the call. (A permitted call from the meshed client adds one line. That is how the log reached 36 in the lab.) That is correct for security and a trap for debugging: the application's own log shows nothing, so the reason has to be looked for in the proxy.

### Tear it down

```bash
# [mac]
kubectl delete namespace shop plain
helm uninstall istiod istio-base -n istio-system
kubectl delete namespace istio-system
kubectl get crd -o name | grep istio.io | xargs kubectl delete
rm -rf istio-1.31.2
```

`helm uninstall` removes what the chart created from templates and leaves its CRDs, as Act VII lesson 08c said it would; the third line removes the 15 that remain. The last line removes the downloaded tarball directory.

> **Check yourself**
>
> 1. A Pod's manifest names one container and the Pod runs two. Which Kubernetes mechanism added the second, and in which list of the Pod spec is it?
> 2. Why do the `RETURN` rules with `--uid-owner 1337` exist? What happens without them?
> 3. In permissive mode, an unmeshed Pod calls a meshed one. What does the receiving proxy's counter record for the sender?
> 4. After `STRICT`, the unmeshed client's `curl` exits 56. Which component refused the call, and how do you know the application never saw it?
> 5. The proxy's endpoint list holds the Pod IP and the client dialled the ClusterIP. What does that tell you about where the choice of Pod now happens?

> **You understand this when you can** explain that injection is a mutating admission step that adds a proxy and an init container which writes `REDIRECT` rules; read `ISTIO_INBOUND`/`ISTIO_OUTPUT` and say what each `RETURN` is for; say what a SPIFFE identity is made of; and distinguish permissive from strict, including what a refused plain call looks like to the caller.

**New words:** service mesh · workload identity · `PeerAuthentication`

**Not in this lesson:** what a second program in every Pod costs and breaks, in time and in memory (09c); and what a mesh lets you *do* with the control it gives you, such as a canary (09d). Ambient mode, which has no per-Pod proxy, is described in 09c and not run.

**Where you are now:** a mesh is the 03e redirect, installed by a mutating webhook, with an identity-checked TLS connection between two proxies. The application is unchanged.

**Which raises:** the proxy starts *beside* the app, and the app starts at about the same time. **So what happens to the app's first request if it leaves before its proxy is ready, and to a Job that finishes while its proxy keeps running?**

---

↑ **[Act X overview](README.md)** · Prev: **[Encryption between Pods](09-encryption-between-pods.md)** · Next: **[When the sidecar bites](09c-when-the-sidecar-bites.md)** →
