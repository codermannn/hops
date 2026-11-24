# Argo CD — order, and many Applications

A platform team has thirty services, and each one is an Argo CD `Application` somebody applied by hand. Two things go wrong in the same week.

First, a service that needs a database fails its first requests because the database was not ready when the service started, and works on the second try, which nobody understands. Second, a new cluster needs all thirty Applications created again, and the only record of them is a shell history.

[Lesson 08d](08d-argo-cd.md) applied one Application and read what it reported. This lesson fixes both problems.

> **Predict first —** commit to an answer for each, then look.
> (a) A slow `db` and an `api` that should follow it, with no ordering declared: how far apart are they created?
> (b) The same pair with one number added to `api`: how far apart now?
> (c) You delete one Application's file from the folder that describes your Applications. What happens to the Application, and to what it deployed?

### The bench

This lesson is self-contained, so if you cleaned up after lesson 08d, this rebuilds everything it needs. Argo CD, then a Git server (`git daemon` in a Pod) so there are no Git credentials, then a port-forward:

```bash
# [lab]
kubectl create namespace argocd
kubectl apply -n argocd --server-side \
  -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.0/manifests/install.yaml
kubectl -n argocd rollout status deploy/argocd-server --timeout=240s
kubectl -n argocd rollout status statefulset/argocd-application-controller --timeout=240s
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
kubectl -n argocd port-forward svc/gitd 9418:9418    # leave this running; use a second terminal
```

`--enable=receive-pack` lets you push, which is right for a lab and wrong for anything else. In the second terminal, an empty repo and two helpers. `app` applies an Application for a folder of the repo, and `push` commits and pushes:

```bash
# [mac]
mkdir -p ~/fleet-lab && cd ~/fleet-lab
git clone -q git://localhost:9418/fleet.git fleet && cd fleet
git config user.email you@example.com && git config user.name you
app(){ kubectl apply -f - <<EOF
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata: { name: $1, namespace: argocd }
spec:
  project: default
  source: { repoURL: "git://gitd.argocd.svc:9418/fleet.git", targetRevision: main, path: apps/$1 }
  destination: { server: "https://kubernetes.default.svc" }
  syncPolicy: { automated: {} }
EOF
}
push(){ git add -A && git commit -q -m "$1" && git push -q origin HEAD:main; }
```

`app` and `push` live only in this terminal, so paste them again in a new one. `automated: {}` means "sync on every change, but do not prune or self-heal", which is enough here.

### Waves: order that you declare

A folder of manifests has no dependency information. Lesson 08b's `00-` file prefix was one answer. Argo's answer is a **sync wave**, a number in an annotation. Argo applies objects from the lowest wave up, and **waits for each wave's objects to be healthy** before it starts the next. The default is `0`.

Measure it. This function writes a namespace and two Deployments, `db` and `api`. The `db` takes 12 seconds to pass its readiness probe, and `api` gets the wave number you pass. Make two copies, `plain` with `api` also in wave 0 and `waved` with `api` in wave 1:

```bash
# [mac]
pair(){ d=$1; ns=$2; wapi=$3; mkdir -p apps/$d; cat > apps/$d/all.yaml <<EOF
apiVersion: v1
kind: Namespace
metadata: { name: $ns }
---
apiVersion: apps/v1
kind: Deployment
metadata: { name: db, namespace: $ns }
spec:
  replicas: 1
  selector: { matchLabels: { app: db } }
  template:
    metadata: { labels: { app: db } }
    spec:
      containers:
        - name: c
          image: nginx:1.27-alpine
          readinessProbe: { httpGet: { path: /, port: 80 }, initialDelaySeconds: 12 }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: $ns
  annotations: { argocd.argoproj.io/sync-wave: "$wapi" }
spec:
  replicas: 1
  selector: { matchLabels: { app: api } }
  template:
    metadata: { labels: { app: api } }
    spec:
      containers:
        - name: c
          image: nginx:1.27-alpine
EOF
}
pair plain order-a 0
pair waved order-b 1
push "two orderings"
app plain
app waved
```

```bash
# [lab]
sleep 60
for ns in order-a order-b; do echo "== $ns"
  kubectl -n $ns get deploy -o custom-columns=NAME:.metadata.name,CREATED:.metadata.creationTimestamp --sort-by=.metadata.creationTimestamp
done
```

```
== order-a
NAME   CREATED
api    2026-11-04T22:48:07Z
db     2026-11-04T22:48:07Z
== order-b
NAME   CREATED
db     2026-11-04T22:48:07Z
api    2026-11-04T22:48:20Z
```

Answers (a) and (b): the same second without waves, and 13 seconds apart with one number. That is at least the 12-second readiness delay, plus Argo's own time to notice that `db` is healthy (on another run it was 21 seconds). The wave did not make `db` faster, it made `api` **wait**.

A CRD and an instance of it in one folder is the classic case for a wave, with `-1` on the CRD so the kind exists first. Argo sorts the kinds it knows (CRDs and namespaces early), so it usually works without. I saw it fail once with `ensure CRDs are installed first`, and then succeed twice on the same files, and could not make it repeat. Treat the annotation as cheap insurance, not a diagnosis.

### Thirty Applications: the loop on its own configuration

The second problem is creating the Applications themselves. Describe them in Git as well: a folder of `Application` manifests, and one Application, the **root**, whose source is that folder. This is **app of apps**. First the folder, with two small apps to manage:

```bash
# [mac]
mkdir -p bootstrap
for n in alpha beta; do mkdir -p apps/$n
cat > apps/$n/all.yaml <<EOF
apiVersion: v1
kind: Namespace
metadata: { name: $n }
---
apiVersion: apps/v1
kind: Deployment
metadata: { name: site, namespace: $n }
spec:
  replicas: 1
  selector: { matchLabels: { app: site } }
  template:
    metadata: { labels: { app: site } }
    spec:
      containers:
        - name: c
          image: nginx:1.27-alpine
EOF
cat > bootstrap/$n.yaml <<EOF
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: $n
  namespace: argocd
  finalizers: [resources-finalizer.argocd.argoproj.io]
spec:
  project: default
  source: { repoURL: "git://gitd.argocd.svc:9418/fleet.git", targetRevision: main, path: apps/$n }
  destination: { server: "https://kubernetes.default.svc" }
  syncPolicy: { automated: { prune: true, selfHeal: true } }
EOF
done
push "two apps, described as Applications"
```

The `finalizers` line is a marker that makes Kubernetes **wait** before it deletes the object. Argo's marker says "first delete everything this Application deployed". Without it, deleting an Application leaves its objects behind, which is what lesson 08d's cleanup relied on. Now the root, and a look:

```bash
# [lab]
kubectl -n argocd delete application plain waved
kubectl apply -f - <<'EOF'
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: root
  namespace: argocd
  finalizers: [resources-finalizer.argocd.argoproj.io]
spec:
  project: default
  source: { repoURL: "git://gitd.argocd.svc:9418/fleet.git", targetRevision: main, path: bootstrap }
  destination: { server: "https://kubernetes.default.svc", namespace: argocd }
  syncPolicy: { automated: { prune: true, selfHeal: true } }
EOF
sleep 40
kubectl -n argocd get applications
kubectl get ns alpha beta
```

```
NAME    SYNC STATUS   HEALTH STATUS
alpha   Synced        Healthy
beta    Synced        Healthy
root    Synced        Healthy
NAME    STATUS   AGE
alpha   Active   39s
beta    Active   39s
```

Kubernetes may warn that the finalizer name is not domain-qualified. Argo's documented name works. The root created both children, and each child deployed its app. Now question (c). Delete one child's file from the repo and let the root notice:

```bash
# [mac]
git rm -q bootstrap/beta.yaml && push "drop beta"
```

```bash
# [lab]
kubectl -n argocd annotate application root argocd.argoproj.io/refresh=hard --overwrite
sleep 40
kubectl -n argocd get applications
kubectl get ns alpha beta
```

```
NAME    SYNC STATUS   HEALTH STATUS
alpha   Synced        Healthy
root    Synced        Healthy
NAME    STATUS   AGE
alpha   Active   80s
Error from server (NotFound): namespaces "beta" not found
```

Answer (c): the Application is gone, and so is the namespace it deployed. Deleting a file removed a whole service. This is lesson 08b's last sentence made real, **the loop applied to its own configuration**, and it is the argument for reviewing a change under `bootstrap/` more carefully than any other file in the repo. A new cluster needs one command, the root, and the repo does the rest.

### Clean up

```bash
# [lab]
kubectl -n argocd delete application root
kubectl delete -n argocd --server-side -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.0/manifests/install.yaml
kubectl delete namespace argocd order-a order-b
kubectl get all -A | grep -v "kube-system\|local-path-storage"; kubectl get crd
```

Deleting `root` removes `alpha` and its namespace through the finalizers. Stop the port-forward with `Ctrl-C` and `rm -rf ~/fleet-lab`. The last command should show only `service/kubernetes` and no CRDs.

<!-- figure -->

```
   ORDER   a folder has no dependencies; a wave is a number on an object
           wave 0 (default) -> wait for HEALTHY -> wave 1 -> ...
           no waves  : db and api created in the same second
           api = wave 1 : api created 13 s after a db with a 12 s probe
   MANY    root Application --> bootstrap/ (Application files) --> apps/<name>/
           finalizer on a child: deleting it deletes what it deployed
           delete a file under bootstrap/ -> the Application AND its namespace go
```

> **Check yourself —** a teammate removes `bootstrap/beta.yaml` in a pull request titled "tidy up". The root has `prune: true` and `beta` has the finalizer. What does merging it do, and what would you change so it cannot happen by accident?

<details>
<summary>Answer</summary>

Merging deletes the `beta` Application and, through its finalizer, everything it deployed, as the `beta` namespace disappearing showed. To make it deliberate: remove `prune: true` from the root so a deleted file only reports `OutOfSync` (as lesson 08d showed for a deleted manifest), or keep the pruning and require a second reviewer on `bootstrap/`. Dropping the finalizer would not help: the Application would go and its objects would stay behind, unmanaged.

</details>

> **You understand this when you can** say what a sync wave orders by and what the default is; measure the difference a wave makes with two timestamps; describe app of apps as the loop applied to its own configuration; and say what a finalizer on an Application does when the Application is deleted.

**New words:** app of apps · sync wave

**Not in this lesson:** `ApplicationSet`, which generates many Applications from one template (Act X), and Argo's health checks for custom kinds.

**Where you are now** — You can order what Argo applies, and you can describe every Application in Git. Both are still about objects **inside** Kubernetes, kept in line by a controller that is watching them.

**Which raises:** a branch protection rule on GitHub, a DNS record and a cloud database are not Kubernetes objects, and nothing is watching them. Someone switched off a branch rule for a hotfix and it stayed off for a month. What would desired state **with no controller** look like?

---

← Prev: **[Argo CD — the loop with a record](08d-argo-cd.md)** · ↑ **[Act VII overview](README.md)** · Next: **[Adding a kind](09-adding-a-kind.md)** →
