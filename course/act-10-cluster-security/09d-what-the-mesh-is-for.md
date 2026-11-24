# What the mesh is for

Lesson 09c put a price on the mesh: about half a millisecond a call and 30 MB a Pod. A price is only worth paying for something, and until now the something has been encryption and identity, the cheap part.

The use case that usually pays for it is this one. The payments team has a new version, `v2`. It must reach ten per cent of real customers first, and if errors rise it must be taken back in seconds. The application cannot be asked to know about versions, and nobody wants to edit a Deployment's replica count to fake a percentage.

> **Predict first —** commit to an answer for each.
> **(a)** Two Deployments, `v1` and `v2`, one replica each, behind one Service. With no mesh rules, what share of calls reaches `v2`? And what would you have to change to make it ten per cent *without* a mesh?
> **(b)** You tell the mesh "90% to `v1`, 10% to `v2`", and `v2` is broken for half its requests. What share of *all* calls fails?
> **(c)** You add "retry a failed call up to three times". What happens to that share?
> **(d)** You inject a three-second delay into calls that carry a test header, and give the route a one-second timeout. What does the caller see?
> **(e)** The rule is a file in Git. How do you roll back, and how long until traffic follows?

### The bench

You need a **kind** cluster running Kubernetes 1.29 or later, with no leftover `restricted` namespace or default-deny policy in `shop`; plus `helm`, `curl` and `git`. This repeats 09b's install (read 09b for what each piece is). The tarball URL is for an Apple-silicon Mac; pick yours from the [release page](https://github.com/istio/istio/releases/tag/1.31.2).

```bash
# [mac]
curl -sL https://github.com/istio/istio/releases/download/1.31.2/istio-1.31.2-osx-arm64.tar.gz | tar xz
kubectl create namespace istio-system
helm install istio-base istio-1.31.2/manifests/charts/base -n istio-system --wait
helm install istiod istio-1.31.2/manifests/charts/istio-control/istio-discovery -n istio-system \
  --set pilot.resources.requests.memory=256Mi --wait
kubectl create namespace shop
kubectl label namespace shop istio-injection=enabled
kubectl run client -n shop --image=nicolaka/netshoot -- sleep 86400
kubectl wait -n shop --for=condition=Ready pod/client --timeout=120s
```

Now the application: two versions of `payments`, in one Service. `v1` answers `v1`. `v2` answers `v2`, but fails with a 503 for about half of its requests, which is the broken release you are trying to contain. (nginx with a tiny config stands in for both; the mesh does not care what is inside.)

```bash
# [mac]
mkdir payments-routes && cd payments-routes
cat > payments.yaml <<'EOF'
apiVersion: v1
kind: ConfigMap
metadata: {name: nginx-v1}
data:
  default.conf: |
    server { listen 8080; location / { return 200 "v1\n"; } }
---
apiVersion: v1
kind: ConfigMap
metadata: {name: nginx-v2}
data:
  default.conf: |
    split_clients "${request_id}" $flaky { 50% 1; * 0; }
    server { listen 8080; location / { if ($flaky) { return 503 "v2 failed\n"; } return 200 "v2\n"; } }
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: payments-v1}
spec:
  replicas: 1
  selector: {matchLabels: {app: payments, version: v1}}
  template:
    metadata: {labels: {app: payments, version: v1}}
    spec:
      containers:
      - name: payments
        image: nginx:1.27-alpine
        ports: [{containerPort: 8080}]
        volumeMounts: [{name: conf, mountPath: /etc/nginx/conf.d}]
      volumes: [{name: conf, configMap: {name: nginx-v1}}]
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: payments-v2}
spec:
  replicas: 1
  selector: {matchLabels: {app: payments, version: v2}}
  template:
    metadata: {labels: {app: payments, version: v2}}
    spec:
      containers:
      - name: payments
        image: nginx:1.27-alpine
        ports: [{containerPort: 8080}]
        volumeMounts: [{name: conf, mountPath: /etc/nginx/conf.d}]
      volumes: [{name: conf, configMap: {name: nginx-v2}}]
---
apiVersion: v1
kind: Service
metadata: {name: payments}
spec:
  selector: {app: payments}
  ports: [{port: 80, targetPort: 8080, name: http}]
EOF
kubectl apply -n shop -f payments.yaml
kubectl rollout status deploy/payments-v1 -n shop; kubectl rollout status deploy/payments-v2 -n shop
```

The Service port is named `http`. Lesson 09c showed that a name like `tcp-web` would turn off exactly the features this lesson uses, so check port names first whenever a route "does nothing". Define a helper that makes 300 calls from the client and counts what came back:

```bash
# [mac]
versions() { kubectl exec -n shop client -c client -- sh -c 'for i in $(seq 300); do curl -s -m 5 http://payments | head -1; done | sort | uniq -c'; }
versions
```

```
    143 v1
     75 v2
     82 v2 failed
```

That answers the first half of (a). With no rules, the Service spreads calls over its Pods, and with one Pod each that is about half and half: here `v2` took 157 of the 300, and **82 of them (27%) failed**. The only way to send `v2` ten per cent without a mesh is to change the *Pods*: nine `v1` replicas and one `v2` replica. That ties the traffic share to how many Pods you run, and it is a precision a Deployment does not have.

### A rule in a file, committed

The routing rule is two objects. A `DestinationRule` names the two **subsets** (groups of Pods picked by label), and a `VirtualService` says how to divide calls among them. Start with all traffic on `v1`, and put the file in Git:

```bash
# [mac]
git init -q . && git config user.email you@example.com && git config user.name you
cat > routes.yaml <<'EOF'
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata: {name: payments}
spec:
  host: payments
  subsets:
  - {name: v1, labels: {version: v1}}
  - {name: v2, labels: {version: v2}}
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata: {name: payments}
spec:
  hosts: [payments]
  http:
  - route:
    - {destination: {host: payments, subset: v1}, weight: 100}
EOF
git add . && git commit -qm "payments: all traffic to v1"
kubectl apply -n shop -f routes.yaml
sleep 8   # istiod pushes the new rule to the proxies
versions
```

```
    300 v1
```

Every call goes to `v1`, though `v2` is running. This is a **traffic split**: the share of calls each version gets, set apart from how many Pods each has. Now the canary. Edit the file, commit, and apply:

```bash
# [mac]
sed -i '' 's/weight: 100}/weight: 90}\n    - {destination: {host: payments, subset: v2}, weight: 10}/' routes.yaml
git commit -qam "payments: 10% to v2"
kubectl apply -n shop -f routes.yaml
sleep 8
versions
```

```
    267 v1
     22 v2
     11 v2 failed
```

(`sed -i ''` is the macOS form; on Linux it is `sed -i`.) `v2` got 33 of 300 calls, about ten per cent. And `v2` was broken for half its requests, so **11 of 300 calls failed: 3.7%**, against 27% before. That answers (b): ten per cent of the traffic times half of its requests is five per cent in theory, and the measurement is close to that.

### Retries, and what they hide

Add a retry to the same route. The `retries` line is a sibling of `route`:

```bash
# [mac]
echo '    retries: {attempts: 3, retryOn: "5xx"}' >> routes.yaml
git commit -qam "payments: retry 5xx up to 3 times"
kubectl apply -n shop -f routes.yaml
sleep 8
versions
```

```
    277 v1
     22 v2
      1 v2 failed
```

From 11 failures to **1**. When `v2` returns a 503 the client's proxy sends the call again, and half of the retries succeed, so a call needs four failures in a row to reach the user. That answers (c), and it is a **retry** working as intended. Look at what it also did: the error rate users see went from 3.7% to 0.3% while `v2` was exactly as broken as before. A retry hides a broken release from the people who would otherwise notice it. The mesh counts the retries (09b showed the counters), but a dashboard that watches *only* user-visible errors will now say `v2` is fine.

Retrying is also only safe for a call you can repeat. This lesson retried a harmless GET; a retried payment *creation* could charge twice. Whether a route may retry is a decision for each route, not a default to switch on everywhere. (This lesson did not test non-GET calls.)

### Breaking it on purpose: a delay and a timeout

To see how callers behave when a dependency is slow, you do not wait for it to be slow. The mesh can inject the fault. Add a rule that matches only calls carrying a header `x-test: slow`, delays them by three seconds, and gives that route a one-second **timeout**. A **fault injection** rule like this has no effect on anyone who does not send the header:

```bash
# [mac]
python3 - <<'EOF'
s=open("routes.yaml").read()
s=s.replace("  http:\n  - route:","""  http:
  - match:
    - headers: {x-test: {exact: slow}}
    fault:
      delay: {percentage: {value: 100}, fixedDelay: 3s}
    timeout: 1s
    route:
    - destination: {host: payments, subset: v1}
  - route:""")
open("routes.yaml","w").write(s)
EOF
git commit -qam "payments: test header injects a 3 s delay, with a 1 s timeout"
kubectl apply -n shop -f routes.yaml
sleep 8
kubectl exec -n shop client -c client -- curl -s -H 'x-test: slow' -o /dev/null -w '%{http_code} after %{time_total}s\n' http://payments
kubectl exec -n shop client -c client -- curl -s -o /dev/null -w '%{http_code} after %{time_total}s\n' http://payments
kubectl exec -n shop client -c client -- curl -s -m 1 -H 'x-test: slow' -o /dev/null -w '%{http_code}\n' http://payments; echo "curl exit: $?"
```

```
200 after 3.020549s
200 after 0.009755s
000
command terminated with exit code 28
curl exit: 28
```

That answers (d), and not the way the rule reads. The delayed call returned `200` after **3.02 seconds**: the one-second timeout did *not* fire. The injected delay happens *before* the route's timeout starts counting, so the timeout only covers the upstream call that follows. What did bound the wait was the **caller's own** timeout: with `curl -m 1`, the call gave up after a second, with curl exit code 28. So a mesh timeout does not replace the caller's timeout, and testing with an injected delay is how you find out whether the caller *has* one. A caller without a timeout, given this fault, simply waits.

### Roll back from Git

`v2` is broken and retries are hiding it. Take it back by reverting the commits, and apply the result:

```bash
# [mac]
git revert --no-edit $(git rev-list --max-parents=0 HEAD)..HEAD
tail -4 routes.yaml
s=$SECONDS
kubectl apply -n shop -f routes.yaml
until [ "$(kubectl exec -n shop client -c client -- sh -c 'for i in $(seq 60); do curl -s http://payments; done | sort -u | tr "\n" " "')" = "v1 " ]; do :; done
echo "all v1 after $((SECONDS-s)) s"
```

`git rev-list --max-parents=0 HEAD` prints the first commit, and `<first>..HEAD` reverts every commit after it, newest first, so the file is exactly as it was when all traffic went to `v1`. The `until` loop polls, 60 calls at a time, until every answer is `v1`.

```
  hosts: [payments]
  http:
  - route:
    - {destination: {host: payments, subset: v1}, weight: 100}
destinationrule.networking.istio.io/payments unchanged
virtualservice.networking.istio.io/payments configured
all v1 after 1 s
```

All traffic was back on `v1` **1 second** after the apply. That answers (e): a rollback is a `git revert` and an apply, and traffic follows within a second, because the proxies are reconfigured over a live connection and nothing restarts. No Pod was touched. `kubectl apply` was typed here to keep the lesson small; in Act VII lesson 08d, an Argo CD Application watching this directory would apply the revert for you as soon as it was pushed.

### Tear it down

```bash
# [mac]
cd .. && kubectl delete namespace shop
helm uninstall istiod istio-base -n istio-system
kubectl delete namespace istio-system
kubectl get crd -o name | grep istio.io | xargs kubectl delete   # helm leaves a chart's CRDs behind
rm -rf istio-1.31.2 payments-routes
```

> **Check yourself**
>
> 1. Without a mesh, what two things have to change to send exactly ten per cent of calls to a new version? With the mesh, what changes?
> 2. 10% of calls go to a version that fails half the time. What error rate do users see, and what does it become with three retries?
> 3. Why is a retry that hides errors a problem for the team watching the canary?
> 4. A route has `timeout: 1s` and a 3 s injected delay. The caller waits three seconds. Why?
> 5. How do you roll back a bad route, and why is it faster than rolling back a Deployment?

> **You understand this when you can** split traffic by weight independently of replica counts; predict the user-visible error rate of a canary with and without retries; explain what an injected delay tests; and roll a routing change back with `git revert` and say why it takes about a second.

**New words:** traffic split · retry and timeout · fault injection

**Not in this lesson:** automating the decision (a controller that raises the weight while errors stay low and rolls back when they rise: Act XI lesson 05d); and mesh gateways and header-based user targeting.

**Where you are now:** the mesh's price buys you control over *who gets which version* and *how callers fail*, set in a file you can review, commit and revert.

**Which raises:** everything in this act refuses or shapes traffic, and the mesh just changed who gets what by editing one object. **If somebody edits that object by hand at 3 a.m., what is written down about who did it, and what would you have to be recording to notice?**

---

↑ **[Act X overview](README.md)** · Prev: **[When the sidecar bites](09c-when-the-sidecar-bites.md)** · Next: **[Seeing it happen](10-seeing-it-happen.md)** →
