# Argo CD — the loop with a record

On Friday night someone fixed production with `kubectl edit`. It worked, and they went home.

On Monday nobody knows what is running or why. The fix is not in Git. The repo says one thing, the cluster says another, and no tool can tell you which objects the repo was ever responsible for.

[Lesson 08b](08b-gitops.md) wrote a loop for plain manifests in four lines, and found it had no memory: it did not know what it had created, so a deleted file left an orphan nobody could see. [The last lesson](08c-when-the-chart-is-not-yours.md) ended on a `Widget` with no loop behind it. This lesson installs a loop that **somebody else already wrote**, as a new kind with a controller. You will check it against each thing 08b found.

> **Predict first —** commit to an answer for each, then look.
> (a) An object Argo manages is scaled by hand. What does Argo do, with no policy set?
> (b) You turn self-heal on and scale by hand again. How long does the change survive? Lesson 08b's loop took up to ten seconds.
> (c) You delete a manifest from the repo. Lesson 08b's `kubectl diff` exited 0, "in sync". What does Argo say?
> (d) Someone created a Deployment by hand in the same namespace. Does prune delete it?
> (e) You apply an `Application` whose `path` has a typo. What exit code does `kubectl` give, and what does the Application show?

### The bench

Argo CD itself, pinned so your output matches, plus a Git server inside the cluster so there are no Git credentials to set up. Run these in your lab cluster:

```bash
# [lab]
kubectl create namespace argocd
kubectl apply -n argocd --server-side \
  -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.0/manifests/install.yaml
kubectl -n argocd rollout status deploy/argocd-server --timeout=240s
kubectl -n argocd rollout status statefulset/argocd-application-controller --timeout=240s
```

`--server-side` is needed because Argo's CRDs are too large for the annotation a normal `kubectl apply` writes. Look at what was installed. Eight Pods, and three new kinds:

```bash
# [lab]
kubectl -n argocd get pods
kubectl get crd | grep argoproj.io
```

```
NAME                                                READY   STATUS    RESTARTS   AGE
argocd-application-controller-0                     1/1     Running   0          80s
argocd-applicationset-controller-85999c59ff-n8zd8   1/1     Running   0          80s
argocd-dex-server-c8745d55b-7zzkd                   1/1     Running   0          80s
argocd-notifications-controller-f59449897-gvv29     1/1     Running   0          80s
argocd-redis-5dd65bb9cd-597lk                       1/1     Running   0          80s
argocd-repo-server-8bcdd4c4-54m26                   1/1     Running   0          80s
argocd-server-588fbd95b9-7ljvp                      1/1     Running   0          80s
applications.argoproj.io      2026-11-04T00:46:25Z
applicationsets.argoproj.io   2026-11-04T00:46:25Z
appprojects.argoproj.io       2026-11-04T00:46:25Z
```

(Pod name suffixes and ages will differ.) Three of those Pods do this lesson's work:

| Pod | Job |
|---|---|
| `argocd-repo-server` | clones the repo and renders the manifests |
| `argocd-application-controller` | compares them to the cluster, applies the difference, writes `.status` |
| `argocd-server` | the web UI and API, not used here |

And `Application` is a **new kind** (lesson 09 shows what that means): Argo's controller is the loop, and the object is what you hand it. Now a Git server, which is only `git daemon` in a Pod, and a port-forward so you can push to it:

```bash
# [lab]
kubectl -n argocd apply -f - <<'EOF'
apiVersion: apps/v1
kind: Deployment
metadata: { name: gitd }
spec:
  replicas: 1
  selector: { matchLabels: { app: gitd } }
  template:
    metadata: { labels: { app: gitd } }
    spec:
      containers:
        - name: gitd
          image: alpine:3.22
          command: ["sh","-c","apk add --no-cache git git-daemon >/dev/null && git init -q --bare /srv/fleet.git && exec git daemon --base-path=/srv --export-all --enable=receive-pack --reuseaddr"]
          ports: [{ containerPort: 9418 }]
---
apiVersion: v1
kind: Service
metadata: { name: gitd }
spec:
  selector: { app: gitd }
  ports: [{ port: 9418 }]
EOF
kubectl -n argocd rollout status deploy/gitd --timeout=120s
kubectl -n argocd port-forward svc/gitd 9418:9418    # leave this running; use a second terminal for the rest
```

`--enable=receive-pack` allows pushes, which is fine for a lab and wrong for anything else. In the second terminal, the repo, with the same Deployment as lesson 08b but in a namespace called `shop`:

```bash
# [mac]
mkdir -p ~/fleet-lab && cd ~/fleet-lab
git clone -q git://localhost:9418/fleet.git fleet && cd fleet
git config user.email you@example.com && git config user.name you
mkdir -p apps/web
printf 'apiVersion: v1\nkind: Namespace\nmetadata: { name: shop }\n' > apps/web/ns.yaml
cat > apps/web/web.yaml <<'EOF'
apiVersion: apps/v1
kind: Deployment
metadata: { name: web, namespace: shop }
spec:
  replicas: 2
  selector: { matchLabels: { app: web } }
  template:
    metadata: { labels: { app: web } }
    spec:
      containers:
        - name: c
          image: nginx:1.27-alpine
EOF
git add -A && git commit -q -m "web, two replicas" && git push -q origin HEAD:main
```

### An Application is a request to a controller

An `Application` has three questions in it. **Where is the desired state?** (`source`). **Where does it go?** (`destination`, where `https://kubernetes.default.svc` means "this cluster".) **Which rules apply?** (`project`, a named set of limits on repos and namespaces, left at `default` here). The address `gitd.argocd.svc` is the Service above, which the cluster resolves and your laptop does not.

```bash
# [lab]
kubectl apply -f - <<'EOF'
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata: { name: web, namespace: argocd }
spec:
  project: default
  source:
    repoURL: git://gitd.argocd.svc:9418/fleet.git
    targetRevision: main
    path: apps/web
  destination:
    server: https://kubernetes.default.svc
EOF
sleep 15
kubectl -n argocd get application web
kubectl get ns shop
```

```
NAME   SYNC STATUS   HEALTH STATUS
web    OutOfSync     Missing
Error from server (NotFound): namespaces "shop" not found
```

Nothing was applied. Argo read the repo, rendered it, compared it to the cluster and wrote the result into the object. The two columns answer different questions:

| Column | Question | Values you will meet |
|---|---|---|
| `SYNC STATUS` | does the cluster match the repo? | `Synced`, `OutOfSync`, `Unknown` (could not compare) |
| `HEALTH STATUS` | are the objects it manages working? | `Healthy`, `Missing`, `Progressing`, `Degraded` |

That is lesson 08b's `kubectl diff` exit code as a field, per object:

```bash
# [lab]
kubectl -n argocd get application web \
  -o jsonpath='{.status.sync.status} {.status.sync.revision}{"\n"}{range .status.resources[*]}{.kind}/{.name} {.status}{"\n"}{end}'
```

```
OutOfSync ba788c7a0bb605a6e39d2aeb3c09728a5a70c611
Namespace/shop OutOfSync
Deployment/web OutOfSync
```

(Your commit hash will differ.) Ask for the first sync by writing an `operation` into the object. The controller watches `Application` objects, sees it and runs the sync:

```bash
# [lab]
kubectl -n argocd patch application web --type merge -p '{"operation":{"sync":{}}}'
sleep 25
kubectl -n argocd get application web
kubectl -n shop get deploy web -o jsonpath='{.metadata.annotations.argocd\.argoproj\.io/tracking-id}{"\n"}'
```

```
NAME   SYNC STATUS   HEALTH STATUS
web    Synced        Healthy
web:apps/Deployment:shop/web
```

The last line is the thing to remember. Argo wrote an **annotation on the object**, read as *application name : group / kind : namespace / name*. Lesson 08b's loop had no record of what it had created. This one does, in the object itself, and everything below follows from that.

### A hand edit, and how long it lives

```bash
# [lab]
kubectl -n shop scale deploy/web --replicas=5
sleep 12
kubectl -n argocd get application web
kubectl -n shop get deploy web -o jsonpath='replicas={.spec.replicas}{"\n"}'
```

```
NAME   SYNC STATUS   HEALTH STATUS
web    OutOfSync     Healthy
replicas=5
```

Answer (a): Argo noticed within seconds and **did nothing**. With no policy it reports and waits. Now turn on **self-heal**, which tells the controller to undo drift, and scale by hand again with a clock running:

```bash
# [lab]
kubectl -n argocd patch application web --type merge \
  -p '{"spec":{"syncPolicy":{"automated":{"selfHeal":true}}}}'
sleep 10
T0=$(date +%s)
kubectl -n shop scale deploy/web --replicas=5
until [ "$(kubectl -n shop get deploy web -o jsonpath='{.spec.replicas}')" = 2 ]; do sleep 1; done
echo "replicas=2 after $(( $(date +%s) - T0 )) s"
```

```
replicas=2 after 2 s
```

Answer (b): a couple of seconds (it was 1 s on another run). The difference from lesson 08b is the mechanism. **That loop looked at the cluster on a timer. Argo watches the objects it owns and reacts to the change.** The guarantee is still a bound on how long a change survives, as 08b said, and here the bound is so short that `kubectl edit` on a managed object is close to useless as a fix. The **repo** is different: Argo checks it on a timer, so a push is not instant. The annotation `argocd.argoproj.io/refresh=hard` asks it to look now, and you will use it below.

### The deleted file

Add a second Deployment to the repo and let it sync:

```bash
# [mac]
cd ~/fleet-lab/fleet
sed 's/name: web/name: cache/; s/app: web/app: cache/; s/replicas: 2/replicas: 1/' apps/web/web.yaml > apps/web/cache.yaml
git add -A && git commit -q -m "add cache" && git push -q origin HEAD:main
```

```bash
# [lab]
kubectl -n argocd annotate application web argocd.argoproj.io/refresh=hard --overwrite
sleep 15
kubectl -n shop get deploy
```

```
NAME    READY   UP-TO-DATE   AVAILABLE   AGE
cache   1/1     1            1           15s
web     2/2     2            2           4h13m
```

Now decommission it, the way you would a service, and look again:

```bash
# [mac]
git rm -q apps/web/cache.yaml && git commit -q -m "decommission cache" && git push -q origin HEAD:main
```

```bash
# [lab]
kubectl -n argocd annotate application web argocd.argoproj.io/refresh=hard --overwrite
sleep 15
kubectl -n argocd get application web
kubectl -n argocd get application web -o jsonpath='{range .status.resources[*]}{.kind}/{.name} {.status}{"\n"}{end}'
```

```
NAME   SYNC STATUS   HEALTH STATUS
web    OutOfSync     Healthy
Namespace/shop Synced
Deployment/cache OutOfSync
Deployment/web Synced
```

Answer (c), and it is the opposite of lesson 08b. **The repo no longer mentions `cache`, `cache` is still running, and Argo says so**: `Deployment/cache OutOfSync`. `kubectl diff -f` could not, because a deleted file is not in its input. Argo can, because the annotation tells it what it created, so it can look for objects that carry its name and are no longer in the repo.

It still does not delete `cache`. That needs **prune**, off by default, because deleting is the dangerous half of syncing. Create a Deployment by hand in the same namespace, switch prune on, and look again:

```bash
# [lab]
kubectl -n shop create deploy stranger --image=nginx:1.27-alpine
kubectl -n shop get deploy stranger -o jsonpath='tracking=[{.metadata.annotations.argocd\.argoproj\.io/tracking-id}]{"\n"}'
kubectl -n argocd patch application web --type merge \
  -p '{"spec":{"syncPolicy":{"automated":{"prune":true,"selfHeal":true}}}}'
sleep 20
kubectl -n shop get deploy | awk '{print $1}'
kubectl -n argocd annotate application web argocd.argoproj.io/refresh=hard --overwrite
sleep 20
kubectl -n shop get deploy
```

```
deployment.apps/stranger created
tracking=[]
NAME
cache
stranger
web
application.argoproj.io/web annotated
NAME       READY   UP-TO-DATE   AVAILABLE   AGE
stranger   1/1     1            1           40s
web        2/2     2            2           4h14m
```

`cache` is gone and `stranger` is untouched, which answers (d). Two things to read in that. First, **switching prune on did not act for 20 seconds**, and did after a refresh: changing the policy does not by itself start a new comparison. Second, lesson 08b's `--prune` needed a **label selector** you had to get right on day one. Argo's selector is the annotation it wrote itself, so an object it did not create (`tracking=[]`) is never in scope. The cost is the mirror image: **an object made by hand is invisible to Argo**, and a namespace can fill with things nobody tracks.

### A typo that exits 0

Last, prediction (e). Apply an Application whose path has a typo:

```bash
# [lab]
kubectl apply -f - <<'EOF'
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata: { name: typo, namespace: argocd }
spec:
  project: default
  source: { repoURL: "git://gitd.argocd.svc:9418/fleet.git", targetRevision: main, path: apps/wbe }
  destination: { server: "https://kubernetes.default.svc" }
EOF
echo "apply exit: $?"
sleep 12
kubectl -n argocd get application typo
kubectl -n argocd get application typo -o jsonpath='{range .status.conditions[*]}{.type}: {.message}{"\n"}{end}'
echo "resources: [$(kubectl -n argocd get application typo -o jsonpath='{.status.resources}')]"
```

```
application.argoproj.io/typo created
apply exit: 0
NAME   SYNC STATUS   HEALTH STATUS
typo   Unknown       Healthy
ComparisonError: Failed to load target state: failed to generate manifest for source 1 of 1: rpc error: code = Unknown desc = apps/wbe: app path does not exist
resources: []
```

**Exit `0`, and `Healthy`.** The API server accepted the object because it is valid, and the failure lives in a status condition. `Healthy` means "nothing I manage is unhealthy", and the last line shows it manages nothing (`resources: []`), so it is trivially true. An alert on health would stay silent while the whole Application sat unmanaged. Alert on **sync status** and on the `ComparisonError` condition.

### Clean up

Delete the Applications first, then everything this lesson created:

```bash
# [lab]
kubectl -n argocd delete application web typo
kubectl delete namespace shop
kubectl delete -n argocd --server-side -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.0/manifests/install.yaml
kubectl delete namespace argocd
kubectl get all -A | grep -v "kube-system\|local-path-storage" ; kubectl get crd
```

The `web` Application has no finalizer, so deleting it leaves its objects in place, and `delete namespace shop` removes them. The next lesson adds a finalizer so a deleted Application takes its objects with it. Stop the port-forward with `Ctrl-C` and `rm -rf ~/fleet-lab`. The last command should show only `service/kubernetes` and no CRDs.

<!-- figure -->

```
   08b: a loop you wrote            08d: a loop somebody else wrote
   git pull; kubectl apply          Application = source + destination + project
   no memory of what it made        tracking-id ANNOTATION on every object
                                       -> knows what to prune, never touches
                                          what it did not create
   hand edit   : undone in <= 10 s   hand edit : OutOfSync at once; heal ~ 2 s
   deleted file: invisible (diff 0)  deleted file: "Deployment/cache OutOfSync"
   a typo      : -                   apply exits 0; "Unknown / Healthy"
```

> **Check yourself —** a dashboard shows a new Application as `Healthy` and the team treats it as done. Using the `typo` Application above, say how that can be true while nothing is deployed, and which two fields you would read instead.

<details>
<summary>Answer</summary>

`Healthy` summarises the objects Argo manages. When the path does not exist, Argo manages none (`resources: []`), so there is nothing to report as unhealthy: `typo` showed `Unknown` sync and `Healthy` health together. Read the **sync status** (`Unknown` or `OutOfSync` is not done) and the **conditions** (`ComparisonError` names the cause), not the health alone.

</details>

> **You understand this when you can** say what an `Application`'s `source` and `destination` mean and which Pod does which job; explain why Argo knows what to prune and lesson 08b's loop did not, and what that leaves alone; say what self-heal bounds and what it does not stop; and say why a typo in `path` exits 0 and shows `Healthy`.

**New words:** Application · prune

**Not in this lesson:** ordering and many Applications (next lesson), `ApplicationSet` and `AppProject` (Act X), Helm and Kustomize sources, and the `argocd` command line.

**Where you are now** — You can describe a cluster in Git, have a controller keep it that way, and read what it thinks is wrong. You applied one Application by hand. Thirty of them, with a database that must come up before an API, is the Monday problem again one level up.

**Which raises:** one Application was easy to apply and easy to break. Real systems have thirty, and some must start before others. How do you describe the order, and how do you stop creating the Applications themselves by hand?

---

← Prev: **[When the chart is not yours](08c-when-the-chart-is-not-yours.md)** · ↑ **[Act VII overview](README.md)** · Next: **[Argo CD — order, and many Applications](08e-argo-cd-at-scale.md)** →
