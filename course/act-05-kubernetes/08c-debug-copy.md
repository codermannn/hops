# A copy of the Pod — when there's nothing to attach to

The last lesson added a debug container beside a running app. That needs an app that stays running. Here's one that doesn't: an nginx whose start command has a typo in it. It also has one setting, `SITE_NAME`, the way real Deployments carry configuration:

```bash
# [mac]
kubectl create deployment site --image=nginx -- nginx -g 'daemon off;' -c /etc/nginx/nginx.config
kubectl set env deployment/site SITE_NAME=shop
sleep 35
kubectl get pods -l app=site
```

```
NAME                    READY   STATUS   RESTARTS      AGE
site-5949466b6b-bcx4l   0/1     Error    2 (28s ago)   35s
```

Use your Pod's name wherever this lesson writes `<site-pod>`. The status flips between `Error` and lesson 01b's `CrashLoopBackOff` as the kubelet keeps restarting it. The log:

```bash
# [mac]
kubectl logs <site-pod>
```

```
nginx: [emerg] open() "/etc/nginx/nginx.config" failed (2: No such file or directory)
```

nginx can't find the file it was told to use. But what *is* in `/etc/nginx` in this image? The log can't tell you, and neither can the Deployment's YAML, which only lists the image's name.

```mermaid
flowchart LR
  O["site Pod<br/>keeps crashing"] -- "?" --> C["somewhere to look<br/>inside the same image"]
```

*This lesson: how to look inside an app that won't stay up.*

### Try the last lesson's tool first

> **Predict first —** you add a debug container with `--target=nginx` (the crashing container's name). Does it start?

```bash
# [mac]
kubectl debug <site-pod> --image=nicolaka/netshoot --target=nginx --container=dbg -- sleep 3600
sleep 25
kubectl get pod <site-pod> -o jsonpath='{.status.ephemeralContainerStatuses[0].state.waiting.message}{"\n"}'
```

```
failed to generate container "…" spec: failed to generate spec opts: invalid target container: container "…" is not running - in state CONTAINER_EXITED
```

(Container IDs shortened to `…`.) It never starts. `--target` means "join that container's processes", and there's nothing running to join.

### By hand: a Pod from the same image

You don't need the crashing program to look at the image. Start your own Pod from the same image, running `sleep` instead:

```bash
# [mac]
kubectl run by-hand --image=nginx -- sleep 3600
kubectl wait --for=condition=Ready pod/by-hand
kubectl exec by-hand -- ls /etc/nginx
```

```
conf.d  fastcgi_params  mime.types  modules  nginx.conf  scgi_params  uwsgi_params
```

There it is: the file is `nginx.conf`, and the command asked for `nginx.config`. A typo. But this Pod isn't the broken one. It's built from the image alone, not from `site`'s Pod spec:

```bash
# [mac]
kubectl exec by-hand -- sh -c 'echo "SITE_NAME=[$SITE_NAME]"'
```

```
SITE_NAME=[]
```

`site`'s setting isn't there, and neither would be anything else its spec adds: volumes, resource limits, the service account. To copy all of that by hand, you'd fetch the Pod's YAML (`kubectl get pod <site-pod> -o yaml`), strip out what the cluster added (its status, its owner, its name), change the command, and apply it.

### The cluster's way: `--copy-to`

`kubectl debug --copy-to` makes exactly that edited copy for you. In copy mode, `--container` means *which* of the Pod's containers to change, so you need its name. `kubectl create deployment` names a container after its image:

```bash
# [mac]
kubectl get pod <site-pod> -o jsonpath='{.spec.containers[*].name}{"\n"}'
kubectl debug <site-pod> --copy-to=site-debug --container=nginx -- sleep 3600
kubectl wait --for=condition=Ready pod/site-debug
kubectl exec site-debug -- sh -c 'echo "SITE_NAME=[$SITE_NAME]"'
```

```
nginx

SITE_NAME=[shop]
```

The copy has the Deployment's setting, because it was built from the Pod's own spec. And it's the same image, so you can test the fix inside it before touching the Deployment. `nginx -t` checks a config file without starting the server:

```bash
# [mac]
kubectl exec site-debug -- nginx -t -c /etc/nginx/nginx.conf
```

```
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```

The fix goes in the Deployment's command: `nginx.conf`, not `nginx.config`. (`--copy-to` needs a change to make, or it says `error: you must specify --image, --set-image or command arguments.` `--set-image=nginx=<another image>` swaps the image instead, for trying a fixed build.)

Clean up this part:

```bash
# [mac]
kubectl delete pod by-hand site-debug
kubectl delete deployment site
```

### A copy is a new Pod

A new name, a new IP, a new network namespace, and none of the old one's live state. Does it keep anything else?

> **Predict first —** `db` accepts traffic only from Pods labelled `app=web` (a lesson 07 policy). You copy the `web` Pod and call `db` from the copy. Does it get in?

`db` runs agnhost, the test server from lesson 03b (`-- /agnhost netexec …` sets its command):

```bash
# [mac]
kubectl create deployment db --image=registry.k8s.io/e2e-test-images/agnhost:2.53 -- /agnhost netexec --http-port=8080
kubectl expose deployment db --port=80 --target-port=8080
kubectl run web --labels=app=web --image=nicolaka/netshoot -- sleep infinity
kubectl rollout status deployment db
kubectl wait --for=condition=Ready pod/web
kubectl apply -f - <<'EOF'
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: { name: db-from-web }
spec:
  podSelector: { matchLabels: { app: db } }
  policyTypes: [ Ingress ]
  ingress:
    - from: [ { podSelector: { matchLabels: { app: web } } } ]
EOF
kubectl debug web --copy-to=web-copy --container=web -- sleep infinity
kubectl wait --for=condition=Ready pod/web-copy
for p in web web-copy; do kubectl exec $p -- curl -s -m 4 -o /dev/null -w "$p: %{http_code}\n" http://db/hostname; done
```

```
web: 200
web-copy: 000
command terminated with exit code 28
```

The copy times out (`000`: curl got no response at all). Look at its labels:

```bash
# [mac]
kubectl get pod web-copy -o jsonpath='web-copy labels: [{.metadata.labels}]{"\n"}'
```

```
web-copy labels: []
```

**None.** `kubectl debug` strips them from a copy on purpose; the next two experiments show why. But without them, the policy doesn't recognise the copy as `web`. So a copy is the wrong tool for "why can't *this* Pod reach the database?": use an ephemeral container for that. `--keep-labels` brings the labels across:

```bash
# [mac]
kubectl debug web --copy-to=web-copy2 --keep-labels --container=web -- sleep infinity
kubectl wait --for=condition=Ready pod/web-copy2
kubectl exec web-copy2 -- curl -s -m 4 -o /dev/null -w 'web-copy2: %{http_code}\n' http://db/hostname
```

```
web-copy2: 200
```

### Keeping labels on a Deployment's Pod

Lesson 01 said a Deployment works through a ReplicaSet, the controller that keeps N copies. How does it decide which Pods are its own?

```bash
# [mac]
kubectl get replicaset -l app=db -o wide
```

```
NAME           DESIRED   CURRENT   READY   AGE   CONTAINERS   IMAGES                                         SELECTOR
db-77c98c764   1         1         1       8s    agnhost      registry.k8s.io/e2e-test-images/agnhost:2.53   app=db,pod-template-hash=77c98c764
```

A **selector**, like a Service's (lesson 04): any Pod carrying `app=db` and `pod-template-hash=77c98c764` counts as one of its copies. (`pod-template-hash` is lesson 01b's template fingerprint, written into each Pod as a label.)

> **Predict first —** you copy the `db` Pod *with* its labels. The ReplicaSet wants exactly one. What happens to the copy?

This copy adds a container, `probe`, rather than changing one: `--image` with a new `--container` name *adds*.

```bash
# [mac]
DB=$(kubectl get pods -l app=db -o jsonpath='{.items[0].metadata.name}')
kubectl debug $DB --copy-to=db-copy --keep-labels --image=nicolaka/netshoot --container=probe -- sleep infinity
sleep 3
kubectl get pod db-copy
kubectl get events --field-selector reason=SuccessfulDelete -o custom-columns=OBJECT:.involvedObject.name,MESSAGE:.message | tail -1
```

```
Error from server (NotFound): pods "db-copy" not found

db-77c98c764   Deleted pod: db-copy
```

(`.involvedObject.name` is the object an event is about: here, the ReplicaSet.) The copy matched the selector, so the ReplicaSet took it as its own, counted two where it wanted one, and deleted the newer, not-yet-ready one. Desired state, working against you.

### Keeping labels on a standalone server

A Pod made with `kubectl run` has no ReplicaSet. Give one a Service (`kubectl expose` works on a single Pod too). With `kubectl run`, the words after `--` are the arguments to the image's own program, which for agnhost is `/agnhost`:

```bash
# [mac]
kubectl run solo --labels=app=solo --image=registry.k8s.io/e2e-test-images/agnhost:2.53 -- netexec --http-port=8080
kubectl expose pod solo --port=80 --target-port=8080
kubectl wait --for=condition=Ready pod/solo
```

> **Predict first —** nothing will adopt a copy of `solo`. You copy it with its labels (and an extra `probe` container). Is anything else interested in a Pod labelled `app=solo`?

```bash
# [mac]
kubectl debug solo --copy-to=solo-copy --keep-labels --image=nicolaka/netshoot --container=probe -- sleep infinity
kubectl wait --for=condition=Ready pod/solo-copy
kubectl get pod solo-copy -o jsonpath='{range .spec.containers[*]}{.name}={.image} {end}{"\n"}'
kubectl get endpointslice -l kubernetes.io/service-name=solo
for i in $(seq 8); do kubectl exec web -- curl -s http://solo/hostname; echo; done | sort | uniq -c
```

```
solo=registry.k8s.io/e2e-test-images/agnhost:2.53 probe=nicolaka/netshoot

NAME         ADDRESSTYPE   PORTS   ENDPOINTS                 AGE
solo-qdmxl   IPv4          8080    10.244.1.46,10.244.1.47   7s

   4 solo
   4 solo-copy
```

The Service is. The copy still runs the original server (container `solo`) next to `probe`, and its labels match the Service's selector. So it joined the EndpointSlice, and your debugging copy is **serving real traffic**: half of all calls. Had you changed its image or command, real users would have got your debug build.

That's why `kubectl debug` drops labels by default. Use `--keep-labels` only when policies must treat the copy as the original, only on a Pod nothing will adopt, and knowing it may join a Service.

**Clean up:**

```bash
# [mac]
kubectl delete pod web web-copy web-copy2 solo solo-copy
kubectl delete service solo db
kubectl delete networkpolicy db-from-web
kubectl delete deployment db
```

> **Check yourself —** you copy a Deployment's Pod with `--keep-labels` so a policy will let it through, and the copy vanishes. A colleague copies a standalone Pod the same way and starts getting complaints from users. What happened in each case?

<details>
<summary>Answer</summary>

Both copies carried the original's labels. The Deployment's Pod belongs to a ReplicaSet whose selector matches them, so the ReplicaSet took the copy as its own, found one Pod too many, and deleted it. The standalone Pod had no owner, so its copy lived, and its labels matched the Service's selector: it joined the EndpointSlice and answered real users with whatever the copy had been changed to run.

</details>

> **You understand this when you can** explain why an ephemeral container can't help a crash-looping Pod, find the cause in the image with a Pod of your own, and say what a `--copy-to` copy keeps that yours doesn't. Name the right `--container` to change, test a fix in the copy, explain why a plain copy fails a label-based policy, and name both `--keep-labels` traps and the selector behind each.

**New words:** `--copy-to` · `--keep-labels`

**Where you are now** — Both tools so far look at Pods. Sometimes the question is about the node itself: its routes, its iptables, its conntrack table. On kind you've used `docker exec`. On a real cluster you usually can't. What does `kubectl debug` give you on a node, and is it enough?

---

← Prev: **[A shell beside the app](08b-kubectl-debug.md)** · ↑ **[Act V overview](README.md)** · Next: **[A shell on the node](08d-debug-node.md)** →
