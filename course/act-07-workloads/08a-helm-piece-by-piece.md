# Helm, piece by piece

Your team's app ships as a Helm chart. You need it in a test namespace with two replicas and a newer image. Last week a teammate's upgrade quietly put production back to one replica, and nobody could say why.

Lesson 08 used Helm without stopping to name its parts. This lesson names them, one command at a time, on the sample chart `helm create` makes.

**So: what is in a chart, what does each command touch, and what does Helm remember?**

### The map first

Four words, and where each one lives:

| Word | What it is | Where it lives |
|---|---|---|
| chart | a folder of templates plus default settings | your laptop |
| values | the settings that fill the blanks | `values.yaml`, plus what you pass in |
| release | one install of a chart, under a name you pick | the cluster, as its revisions |
| revision | a numbered version of a release | one Secret each: `sh.helm.release.v1.<name>.v<N>` |

One chart can be installed many times. Each install is a separate release with its own name.

### Inside a chart

```bash
# [mac]
mkdir -p ~/helm-lab && cd ~/helm-lab && helm create demo
find demo -type f | sort
```

```
demo/.helmignore
demo/Chart.yaml
demo/templates/_helpers.tpl
demo/templates/deployment.yaml
demo/templates/hpa.yaml
demo/templates/httproute.yaml
demo/templates/ingress.yaml
demo/templates/NOTES.txt
demo/templates/service.yaml
demo/templates/serviceaccount.yaml
demo/templates/tests/test-connection.yaml
demo/values.yaml
```

| File | Its job |
|---|---|
| `Chart.yaml` | the label: the chart's name and version |
| `values.yaml` | every setting, with its default |
| `templates/*.yaml` | object files with blanks in them |
| `_helpers.tpl`, `NOTES.txt` | shared template pieces, and text printed after install; neither is an object |

The label:

```bash
# [mac]
grep -v '^#' demo/Chart.yaml | grep -v '^$'
```

```
apiVersion: v2
name: demo
description: A Helm chart for Kubernetes
type: application
version: 0.1.0
appVersion: "1.16.0"
```

There are two versions. `version` is the chart's version, and it changes when the templates change. `appVersion` is the version of the app inside. Remember `1.16.0`, because it comes back in a minute.

### How a blank is filled

```bash
# [mac]
grep -n -E 'replicas|image:' demo/templates/deployment.yaml
grep -A5 '^image:' demo/values.yaml
```

```
9:  replicas: {{ .Values.replicaCount }}
41:          image: "{{ .Values.image.repository }}:{{ .Values.image.tag | default .Chart.AppVersion }}"
```

```
image:
  repository: nginx
  # This sets the pull policy for images.
  pullPolicy: IfNotPresent
  # Overrides the image tag whose default is the chart appVersion.
  tag: ""
```

`{{ .Values.replicaCount }}` means "put the `replicaCount` setting here". `.Values.image.tag | default .Chart.AppVersion` means "use the tag setting, or `appVersion` from `Chart.yaml` if the tag is empty".

> **Predict first —** `tag` is `""` in `values.yaml`. What image will the Deployment run?

### Render: fill the blanks, send nothing

`helm template` prints the finished YAML. It never contacts the cluster.

```bash
# [mac]
helm template mysite ./demo -s templates/deployment.yaml | grep -E '^  name:|replicas:|image:'
```

```
  name: mysite-demo
  replicas: 1
          image: "nginx:1.16.0"
```

**`nginx:1.16.0`.** The empty tag fell back to `appVersion`. The name `mysite-demo` is the release name plus the chart name. `-s` shows only one template file.

What does the whole chart produce?

```bash
# [mac]
helm template mysite ./demo | grep -E '^kind:|replicas:'
helm template mysite ./demo --set autoscaling.enabled=true | grep -E '^kind:|replicas:'
```

```
kind: ServiceAccount
kind: Service
kind: Deployment
  replicas: 1
kind: Pod
```

```
kind: ServiceAccount
kind: Service
kind: Deployment
kind: HorizontalPodAutoscaler
kind: Pod
```

There are seven object templates, but only four objects come out. Each file is wrapped in an `if`, so a setting switches a whole object on or off. Kustomize can't do that.

Turning `autoscaling` on added a HorizontalPodAutoscaler, an object that changes the replica count by load (lesson 10). So the chart drops `replicas:`, to stop the two fighting.

The `Pod` is a test from `templates/tests/`, not part of the app. More on it at install.

### Changing values: `--set` and `-f`

```bash
# [mac]
cat >| ~/helm-lab/staging-values.yaml <<'EOF'
replicaCount: 2
image:
  tag: 1.27-alpine
EOF
helm template mysite ./demo -f ~/helm-lab/staging-values.yaml --set replicaCount=5 \
  -s templates/deployment.yaml | grep replicas:
```

```
  replicas: 5
```

| Way | Use it for | Wins over |
|---|---|---|
| `values.yaml` | the chart's defaults | nothing |
| `-f file.yaml` | your settings, kept in a file | `values.yaml`, and earlier `-f` files |
| `--set key=value` | a one-off change | all of the above |

A misspelled key isn't an error:

```bash
# [mac]
helm template mysite ./demo --set replicaCont=4 -s templates/deployment.yaml | grep replicas:
```

```
  replicas: 1
```

Nothing reads `replicaCont`, so Helm ignores it. Always render and check before you install. `helm lint` checks the chart itself, not your values:

```bash
# [mac]
helm lint ./demo
```

```
==> Linting ./demo
[INFO] Chart.yaml: icon is recommended

1 chart(s) linted, 0 chart(s) failed
```

### Install: send it and record it

```bash
# [mac]
helm install mysite ./demo --namespace helm-lab --create-namespace --wait
```

```
NAME: mysite
LAST DEPLOYED: Sat Dec 12 11:29:38 2026
NAMESPACE: helm-lab
STATUS: deployed
REVISION: 1
DESCRIPTION: Install complete
NOTES:
1. Get the application URL by running these commands:
…
```

Helm reads the same kubeconfig and context as `kubectl`, so it talks to the same cluster. `--create-namespace` makes `helm-lab` if it's missing. `--wait` returns only once the Pods are ready. The `NOTES:` text is `NOTES.txt` after rendering.

```bash
# [mac]
helm list -n helm-lab
kubectl get deploy,svc,pod -n helm-lab
kubectl get secret -n helm-lab --show-labels
```

```
NAME  	NAMESPACE	REVISION	UPDATED                              	STATUS  	CHART     	APP VERSION
mysite	helm-lab 	1       	2026-12-12 11:29:38.024098 +1100 AEDT	deployed	demo-0.1.0	1.16.0
```

```
NAME                          READY   UP-TO-DATE   AVAILABLE   AGE
deployment.apps/mysite-demo   1/1     1            1           15s

NAME                  TYPE        CLUSTER-IP      EXTERNAL-IP   PORT(S)   AGE
service/mysite-demo   ClusterIP   10.96.220.253   <none>        80/TCP    15s

NAME                               READY   STATUS    RESTARTS   AGE
pod/mysite-demo-64fd88745c-wvrrw   1/1     Running   0          15s
```

```
NAME                           TYPE                 DATA   AGE   LABELS
sh.helm.release.v1.mysite.v1   helm.sh/release.v1   1      15s   modifiedAt=1797035393,name=mysite,owner=helm,status=deployed,version=1
```

The test Pod that `helm template` printed is missing. Its template carries the annotation `"helm.sh/hook": test`. A **hook** tells Helm to create an object at a set moment instead of with the install; this one runs only when you type `helm test mysite -n helm-lab`. The Secret is Helm's record of revision 1, as lesson 08 showed.

### Upgrade, and the setting that went missing

```bash
# [mac]
helm upgrade mysite ./demo -n helm-lab -f ~/helm-lab/staging-values.yaml --wait
helm get values mysite -n helm-lab
kubectl get deploy mysite-demo -n helm-lab -o jsonpath='{.spec.replicas} {.spec.template.spec.containers[0].image}{"\n"}'
```

```
USER-SUPPLIED VALUES:
image:
  tag: 1.27-alpine
replicaCount: 2
```

```
2 nginx:1.27-alpine
```

`helm get values` shows what *you* passed in, not the defaults. Add `--all` to see everything.

> **Predict first —** now upgrade again, changing only the tag: `--set image.tag=1.28-alpine`. How many replicas?

```bash
# [mac]
helm upgrade mysite ./demo -n helm-lab --set image.tag=1.28-alpine --wait
kubectl get deploy mysite-demo -n helm-lab -o jsonpath='{.spec.replicas} {.spec.template.spec.containers[0].image}{"\n"}'
```

```
1 nginx:1.28-alpine
```

**Back to 1.** Pass any value to `upgrade` and it starts from the chart's defaults plus only what you pass *this time*. The `-f` file from last time is forgotten. (Pass nothing at all and Helm reuses last time's values.)

`--reuse-values` would keep them, but then nobody can see what is set without asking the cluster. Pass the same `-f` file on every upgrade instead: the file is the record.

### History and rollback

```bash
# [mac]
helm rollback mysite 2 -n helm-lab --wait
helm history mysite -n helm-lab
```

```
REVISION	UPDATED                 	STATUS    	CHART     	APP VERSION	DESCRIPTION
1       	Sat Dec 12 11:29:38 2026	superseded	demo-0.1.0	1.16.0     	Install complete
2       	Sat Dec 12 11:30:00 2026	superseded	demo-0.1.0	1.16.0     	Upgrade complete
3       	Sat Dec 12 11:30:21 2026	superseded	demo-0.1.0	1.16.0     	Upgrade complete
4       	Sat Dec 12 11:30:22 2026	deployed  	demo-0.1.0	1.16.0     	Rollback to 2
```

A rollback doesn't go back to revision 2. It creates revision **4**, a copy of 2. The numbers only go up, just like `kubectl rollout undo` in lesson 02.

`APP VERSION` says `1.16.0` on every row, even though the image changed. It is copied from `Chart.yaml`, not read from what is running.

### Tear down

```bash
# [mac]
helm uninstall mysite -n helm-lab
kubectl get secret -n helm-lab -l owner=helm
kubectl delete namespace helm-lab
rm -rf ~/helm-lab
```

```
release "mysite" uninstalled
No resources found in helm-lab namespace.
namespace "helm-lab" deleted
```

`uninstall` deletes the objects *and* the release's Secrets, so its history is gone too.

<!-- figure -->

```
   HELM, BY WHAT EACH COMMAND TOUCHES

   LAPTOP ONLY                         CLUSTER
   helm create    sample chart         helm install    send + record rev 1
   helm template  fill blanks, print   helm upgrade    send + record rev +1
   helm lint      check the chart      helm rollback N send rev N again, as a NEW rev
                                       helm uninstall  delete objects + records
                                       helm list / history / get values   read records

   VALUES, last one wins:  values.yaml  <  -f file  <  --set
   an upgrade with any value starts from the defaults -> pass your -f file every time
   a misspelled key is ignored, not rejected -> render before you install
```

> **Check yourself —** a teammate fixed a production outage with `helm upgrade app ./chart --set image.tag=1.4.2`. The next morning the app is running a third of its usual Pods. What happened, and what should the command have been?

<details>
<summary>Answer</summary>

The usual replica count was in a values file, passed with `-f` at the last upgrade. This upgrade passed a value with `--set`, so Helm started again from the chart's defaults plus that one value, and the replica count went back to the chart's value. `helm get values app` would show only `image.tag` now. The command should have been `helm upgrade app ./chart -f prod-values.yaml --set image.tag=1.4.2`, or better, the tag changed inside `prod-values.yaml`.

</details>

> **You understand this when you can** name the four parts of a chart and say which become objects; predict an image from `values.yaml` and `Chart.yaml`; say which of `values.yaml`, `-f` and `--set` wins; say which commands touch the cluster; and explain why an upgrade can lose a setting.

**New words:** chart · values · release · revision · hook

**Where you are now** — You can read a chart, render it, install it with your own values, and undo it. Every step either ran on your laptop or was something you typed.

**Which raises:** nothing ran `helm upgrade` unless someone typed it. What if a loop did it for you, from a git repository?

---

← Prev: **[Shipping a set of objects](08-shipping-a-set-of-objects.md)** · ↑ **[Act VII overview](README.md)** · Next: **[GitOps, which you have already built](08b-gitops.md)** →
