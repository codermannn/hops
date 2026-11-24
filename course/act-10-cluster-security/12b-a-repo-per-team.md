# A repo per team

Lesson 12 gave each team a namespace it cannot leave. Then the teams moved to GitOps (Act VII): each team has its own Git repository, and Argo CD applies what is in it.

One day the checkout team's repo gains a file, `clusterrole.yaml`. Nobody reviews it, because it is the team's own repo. Argo CD applies it. It was a `ClusterRole` that can read Secrets in every namespace.

Lesson 12's walls did nothing. A team that cannot create a ClusterRole itself can still put one in Git, and **Argo CD does not act as the team, it acts as itself**, and by default itself is allowed to create anything anywhere. The repo has become a way round every permission you wrote.

Four Argo CD words, from Act VII: an **Application** says "make this folder of this repo exist in this namespace"; a **sync** is Argo making the cluster match it (`Synced` when it does, `OutOfSync` when not); a **project** is the group an Application belongs to; and a *cluster-scoped* kind (a `ClusterRole`, a `Namespace`) is one that lives outside any namespace.

> **Predict first —** commit to an answer for each before you scroll.
> **(a)** An Application in Argo's `default` project syncs a repo containing a Deployment and a ClusterRole. What does Argo show, and does the ClusterRole exist?
> **(b)** You put the Application in a project that allows no cluster-scoped kinds, then push a *new* ClusterRole to the repo. What happens to the Deployment in the same commit?
> **(c)** A team points an Application at the `kube-system` namespace. Does it sync and fail, or never start?
> **(d)** One template generates an Application per team. Someone hand-edits one generated Application's `project`. Does it stick?
> **(e)** You remove a team from the generator's list. What happens to the team's Deployment?
>
> The answers: (a) in "The wall", (b) and (c) in "A project is a fence", (d) and (e) in "One template for every team".

### The bench

A cluster where you are the administrator, as in lesson 12; this lab used the `netlab` cluster, Argo CD v3.6.0 and `kubectl` 1.37. Install Argo CD and a Git server (`git daemon` in a Pod) as in Act VII 08e, with two empty repositories, one per team:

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
          command: ["sh","-c","apk add --no-cache git git-daemon >/dev/null && for r in checkout search; do git init -q --bare /srv/$r.git; done && exec git daemon --base-path=/srv --export-all --enable=receive-pack --reuseaddr"]
          ports: [{ containerPort: 9418 }]
          readinessProbe: { tcpSocket: { port: 9418 }, periodSeconds: 3 }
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

In the second terminal, one repo per team with one Deployment each, and a namespace per team:

```bash
# [mac]
mkdir -p ~/teams-lab && cd ~/teams-lab
for t in checkout search; do
  git clone -q git://localhost:9418/$t.git $t && cd $t
  git config user.email you@example.com && git config user.name you
  mkdir deploy
  cat > deploy/app.yaml <<EOF
apiVersion: apps/v1
kind: Deployment
metadata: { name: $t }
spec:
  replicas: 1
  selector: { matchLabels: { app: $t } }
  template:
    metadata: { labels: { app: $t } }
    spec:
      containers:
      - name: $t
        image: registry.k8s.io/pause:3.10
        resources: { requests: { cpu: 50m, memory: 16Mi } }
EOF
  git add -A && git commit -q -m "$t app" && git push -q origin HEAD:main && cd ..
  kubectl create namespace shop-$t
done
```

### The wall

Now the checkout team adds a role to its repo, and an Application in the default project syncs the repo:

```bash
# [mac]
cd ~/teams-lab/checkout
cat > deploy/clusterrole.yaml <<'EOF'
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata: { name: checkout-debug }
rules:
- apiGroups: [""]
  resources: [secrets]
  verbs: [get, list]
EOF
git add -A && git commit -q -m "add debug role" && git push -q origin HEAD:main
kubectl apply -f - <<'EOF'
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata: { name: checkout, namespace: argocd }
spec:
  project: default
  source: { repoURL: "git://gitd.argocd.svc:9418/checkout.git", targetRevision: main, path: deploy }
  destination: { server: "https://kubernetes.default.svc", namespace: shop-checkout }
  syncPolicy: { automated: {} }
EOF
sleep 40
kubectl -n argocd get application checkout
kubectl get clusterrole checkout-debug -o jsonpath='{.rules}{"\n"}'
```

```
NAME       SYNC STATUS   HEALTH STATUS
checkout   Synced        Healthy
[{"apiGroups":[""],"resources":["secrets"],"verbs":["get","list"]}]
```

That is (a): `Synced`, `Healthy`, and the role exists. Argo has done nothing wrong; it was told to make the cluster match Git, and Git said so. Every `Application` belongs to a **project**, and the `default` project allows any repo, any destination and every kind of object.

### A project is a fence

An `AppProject` says what the Applications inside it may do. It has three fences: which repos they may read (`sourceRepos`), which clusters and namespaces they may write (`destinations`), and which *cluster-scoped* kinds they may create (`clusterResourceWhitelist`). An empty whitelist means none:

Create it and move the Application into it. Then look at what the move did to the role that is already live:

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata: { name: checkout, namespace: argocd }
spec:
  description: the checkout team
  sourceRepos:
  - git://gitd.argocd.svc:9418/checkout.git
  destinations:
  - { server: "https://kubernetes.default.svc", namespace: shop-checkout }
  clusterResourceWhitelist: []
EOF
kubectl -n argocd patch application checkout --type=merge -p '{"spec":{"project":"checkout"}}'
sleep 25
kubectl -n argocd get application checkout
kubectl get clusterrole checkout-debug -o jsonpath='{.rules}{"\n"}'
```

```
NAME       SYNC STATUS   HEALTH STATUS
checkout   Synced        Healthy
[{"apiGroups":[""],"resources":["secrets"],"verbs":["get","list"]}]
```

Nothing happened. A project stops *new* applies; it does not clean up the past. Remove the role from the repo and from the cluster yourself:

```bash
# [mac]
cd ~/teams-lab/checkout
git rm -q deploy/clusterrole.yaml && git commit -q -m "drop debug role" && git push -q origin HEAD:main
kubectl delete clusterrole checkout-debug
```

Now do what the team will do next, in one commit: scale the Deployment to two replicas *and* add a second role.

```bash
# [mac]
sed -i.bak 's/replicas: 1/replicas: 2/' deploy/app.yaml && rm deploy/app.yaml.bak
cat > deploy/clusterrole2.yaml <<'EOF'
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata: { name: checkout-admin }
rules:
- apiGroups: ["*"]
  resources: ["*"]
  verbs: ["*"]
EOF
git add -A && git commit -q -m "scale and add admin role" && git push -q origin HEAD:main
kubectl -n argocd annotate application checkout argocd.argoproj.io/refresh=hard --overwrite
sleep 25
kubectl -n argocd get application checkout
kubectl -n argocd get application checkout -o jsonpath='{.status.operationState.message}{"\n"}'
kubectl -n shop-checkout get deploy checkout
kubectl get clusterrole checkout-admin
```

```
NAME       SYNC STATUS   HEALTH STATUS
checkout   OutOfSync     Healthy
one or more synchronization tasks are not valid: resource rbac.authorization.k8s.io:ClusterRole is not permitted in project checkout. Retrying attempt #3 at 2026-11-06T04:07:52Z.
NAME       READY   UP-TO-DATE   AVAILABLE   AGE
checkout   1/1     1            1           89m
Error from server (NotFound): clusterroles.rbac.authorization.k8s.io "checkout-admin" not found
```

That is (b). The role was refused, and so was the *whole sync*: the Deployment is still at one replica although the commit asked for two. The message says one task is not valid; the Application stays `OutOfSync` and retries. This is a feature (a half-applied commit is worse), but a team will read it as "my deploy is stuck" and needs to be told why.

Now (c), and the other two fences. Two throwaway Applications, one pointed at `kube-system` and one at the other team's repo:

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata: { name: probe-ns, namespace: argocd }
spec:
  project: checkout
  source: { repoURL: "git://gitd.argocd.svc:9418/checkout.git", targetRevision: main, path: deploy }
  destination: { server: "https://kubernetes.default.svc", namespace: kube-system }
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata: { name: probe-repo, namespace: argocd }
spec:
  project: checkout
  source: { repoURL: "git://gitd.argocd.svc:9418/search.git", targetRevision: main, path: deploy }
  destination: { server: "https://kubernetes.default.svc", namespace: shop-checkout }
EOF
sleep 15
for a in probe-ns probe-repo; do kubectl -n argocd get application $a -o jsonpath='{range .status.conditions[*]}{.type}: {.message}{"\n"}{end}'; done
kubectl -n argocd delete application probe-ns probe-repo
```

```
InvalidSpecError: application destination server 'https://kubernetes.default.svc' and namespace 'kube-system' do not match any of the allowed destinations in project 'checkout'
InvalidSpecError: application repo git://gitd.argocd.svc:9418/search.git is not permitted in project 'checkout'
```

These two never start: the refusal is on the Application itself (`InvalidSpecError`), before any sync is tried. The cluster-scoped fence only spoke when a sync tried to create a role, which is why it needed a real commit to show itself.

The fence is only as good as who writes it. An Application's `project` field is written by whoever can create the Application, so the platform team must be the only one who can, in the `argocd` namespace. Lesson 12's per-namespace grant does exactly that: the teams hold nothing in `argocd`.

### One template for every team

Writing an Application and a project by hand for every team is lesson 12's problem again. An `ApplicationSet` is a template plus a **generator**, and Argo creates one Application per item the generator yields. Here the generator is a list of team names; the template fills each team's name into its project, repo and namespace. Delete the by-hand Application first, create the second team's project, and then the set:

```bash
# [mac]
kubectl -n argocd delete application checkout
kubectl apply -f - <<'EOF'
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata: { name: search, namespace: argocd }
spec:
  sourceRepos: ["git://gitd.argocd.svc:9418/search.git"]
  destinations: [{ server: "https://kubernetes.default.svc", namespace: shop-search }]
  clusterResourceWhitelist: []
---
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata: { name: teams, namespace: argocd }
spec:
  generators:
  - list:
      elements:
      - { team: checkout }
      - { team: search }
  template:
    metadata: { name: "{{team}}" }
    spec:
      project: "{{team}}"
      source: { repoURL: "git://gitd.argocd.svc:9418/{{team}}.git", targetRevision: main, path: deploy }
      destination: { server: "https://kubernetes.default.svc", namespace: "shop-{{team}}" }
      syncPolicy: { automated: { prune: true } }
EOF
sleep 30
kubectl -n argocd get application
kubectl -n shop-search get deploy
```

```
NAME       SYNC STATUS   HEALTH STATUS
checkout   OutOfSync     Healthy
search     Synced        Healthy

NAME     READY   UP-TO-DATE   AVAILABLE   AGE
search   1/1     1            1           30s
```

Both teams' Applications exist from one object. `checkout` is still `OutOfSync` for the same reason as before: its repo still holds the second role. The set did not hide the fence; it reproduced it. Now (d), a hand edit:

```bash
# [mac]
kubectl -n argocd patch application search --type=merge -p '{"spec":{"project":"default"}}'
kubectl -n argocd get application search -o jsonpath='{.spec.project}{"\n"}'
```

```
application.argoproj.io/search patched
search
```

The patch was accepted, and by the time the next command read the field the set had already put it back. The set is the owner of its Applications and keeps them equal to the template. That makes the template the one place to change what a team may do, and a hand edit a change that lasts seconds. Finally (e), take a team out of the list:

```bash
# [mac]
kubectl -n argocd patch applicationset teams --type=json \
  -p '[{"op":"remove","path":"/spec/generators/0/list/elements/1"}]'
sleep 15
kubectl -n argocd get application
kubectl -n shop-search get deploy
```

```
NAME       SYNC STATUS   HEALTH STATUS
checkout   OutOfSync     Healthy

No resources found in shop-search namespace.
```

The `search` Application went, and so did its Deployment: Applications made by a set carry Argo's `resources-finalizer`, which deletes what they deployed before the Application itself goes. Taking a team out of a list *deletes what they run*. That is the right behaviour for decommissioning a team and a dangerous one for a typo in a list, so the list should live in a repo that gets a review (Act VII 08b), not on someone's laptop.

### Tear it down

```bash
# [mac]
kubectl delete applicationset teams -n argocd
kubectl delete appproject checkout search -n argocd
kubectl delete namespace shop-checkout shop-search argocd
kubectl get crd -o name | grep argoproj.io | xargs kubectl delete
kubectl get clusterrole,clusterrolebinding -o name | grep argocd | xargs kubectl delete
```

Stop the port-forward (Ctrl-C in its terminal) and delete `~/teams-lab`.

> **Check yourself**
>
> 1. A team's Application syncs from a repo containing a Deployment and a ClusterRole, in a project with an empty `clusterResourceWhitelist`. What does the Application show, and does the Deployment in the same commit deploy?
> 2. Which of the three fences shows up as an `InvalidSpecError` on the Application, and which only when a sync tries to create the object?
> 3. After you put a team in a restrictive project, a ClusterRole it applied earlier is still in the cluster. Why?
> 4. Who must be unable to write to the `argocd` namespace for a project to mean anything?
> 5. You delete a team's element from an ApplicationSet's list. What happens to what the team runs?

> **You understand this when you can** say why a repository is a way round RBAC; write an `AppProject` with the three fences and say what each refuses and when; explain the `OutOfSync` message and why the Deployment waits with the ClusterRole; and write an `ApplicationSet` that creates one Application per team and say what removing an item from it does.

**New words:** AppProject · ApplicationSet · generator · sync

**Not in this lesson:** generators that read the list from Git directories or from a cluster list, per-team Argo permissions to *see* only their own Applications (Argo's own RBAC), and sync windows.
**Where you are now:** teams deploy from their own repos, each inside a fence that its repo cannot widen (so long as only the platform team can write to `argocd`), and a new team is one project and one list item.

**Which raises:** every fence in this act is a statement that somebody believed. **How do you check, on a cluster you did not build, that the fences are where you think they are?**

---

↑ **[Act X overview](README.md)** · Prev: **[Many teams, one cluster](12-many-teams-one-cluster.md)** · Next: **[Test yourself](test-yourself.md)** →
