# The API server is a filesystem

A colleague backs up the cluster every night with `kubectl get all -A -o yaml > backup.yaml`. Before
you trust that file, you need to know where a cluster actually keeps its objects.

A Pod seems to exist in three places. Here is what each one holds:

| Where | What is there | How you look |
|---|---|---|
| the node | the *consequences*: a container, its config, a directory | `docker exec <node> …` |
| the API server | a tree of paths you can GET, PUT and DELETE | `kubectl get --raw <path>` |
| etcd, the cluster's database | the record itself, one key per object | `etcdctl get <key>` |

### Is the Pod on its node?

Make one Pod. The image starts its own program, `/http-echo`; the words after `--` are that
program's arguments: the text it answers with, and the port it listens on.

```bash
# [mac]
kubectl run db-0 --image=hashicorp/http-echo -- -text=db-0 -listen=:5432
kubectl wait --for=condition=Ready pod/db-0 --timeout=90s
kubectl get pod db-0 -o wide
```

```
pod/db-0 created
pod/db-0 condition met
NAME   READY   STATUS    RESTARTS   AGE   IP             NODE            NOMINATED NODE   READINESS GATES
db-0   1/1     Running   0          2s    10.244.1.107   netlab-worker   <none>           <none>
```

It runs on `netlab-worker`. `kubectl get pod db-0 -o yaml` prints a document. Is that document on
`netlab-worker`'s disk?

You need something to search for that only the document contains. The API server notes which tool
wrote each part of an object, in a list called `managedFields`. Entry `[0]` is the tool that
created it:

```bash
# [mac]
kubectl get pod db-0 -o jsonpath='{.metadata.managedFields[0].manager}{"\n"}'
```

```
kubectl-run
```

> **Predict first —** search everywhere `netlab-worker` keeps state for `kubectl-run`. How many
> files will contain it? Then search for `-text=db-0`, the container's argument. Same answer?

A Linux machine keeps its configuration and state under `/etc`, `/var` and `/run`, so those are the
three places to search:

```bash
# [mac]
docker exec netlab-worker sh -c 'grep -rl kubectl-run /etc /var /run 2>/dev/null | wc -l'
docker exec netlab-worker sh -c 'grep -rlF -e -text=db-0 /etc /var /run 2>/dev/null'
```

`-r` searches every file below each directory, `-l` prints only file names, and `2>/dev/null` hides
the noise from files that cannot be read. `-F -e` is needed because the second pattern starts with
`-`, which `grep` would otherwise read as an option.

```
0
/var/lib/containerd/io.containerd.metadata.v1.bolt/meta.db
/run/containerd/io.containerd.runtime.v2.task/k8s.io/8b4d8401af51f9303199e3377751329aaf8664a313ef8f393bc542a98d212c0d/config.json
```

**Zero files hold the document.** The container's argument is there, in the container runtime's
own files. That is the consequence. The kubelet on this node watches the API server for Pods
assigned to it, and built a container from what it was sent. It never kept the Pod itself.

### The paths are the API

So where did `kubectl` get the document from? Strip `kubectl get` down to the request it makes:

```bash
# [mac]
kubectl get --raw /api/v1/namespaces/default/pods/db-0 | head -c 120; echo
```

`head -c 120` keeps the first 120 characters, and `echo` adds the newline the cut removed.

```
{"kind":"Pod","apiVersion":"v1","metadata":{"name":"db-0","namespace":"default","uid":"6bd39783-e524-4d62-b51a-54021a2b7
```

That is a **path**. `GET` on a path returns the object, `PUT` replaces it and `DELETE` removes it.
`/api/v1/namespaces/default/pods` without the name lists everything in it, the way reading a
directory does. Every kind follows one pattern:

| Kind (its API version, from `kubectl api-resources`) | Path |
|---|---|
| in a namespace, version `v1` (Pod, Service) | `/api/v1/namespaces/<ns>/<plural>/<name>` |
| not in a namespace, version `v1` (Node) | `/api/v1/<plural>/<name>` |
| any other group, such as `apps/v1` (Deployment) | `/apis/<group>/<version>/` then the same rest |

A cluster can also gain new paths: a **CustomResourceDefinition (CRD)** adds a kind, and its
objects get paths like any other ([Act VII 09](../act-07-workloads/09-adding-a-kind.md) builds one).

Act I said it: *"everything is a file" is a claim about the **interface**, not a claim that bytes
exist anywhere.* A `/proc` file runs a function when you read it, and the API server does the same.
So what does it read from?

### What is behind the paths?

**etcd**, a key-value store. It is the only component in the control plane that keeps state. The
scheduler, the controller manager and the kubelets keep nothing that cannot be rebuilt. Lose etcd
and the cluster is gone.

etcd runs as a Pod in `kube-system`, and its image ships the client `etcdctl`. etcd uses **mutual
TLS**: both sides show a certificate. So every call needs three files from
`/etc/kubernetes/pki/etcd/` on the control-plane node, which the etcd Pod mounts at the same path:

- `ca.crt`, to check etcd's certificate;
- `server.crt` and `server.key`, to prove who you are. This is etcd's own certificate, and it is
  allowed to act as a client too, so it is the shortest choice.

[Lesson 04](04-the-clusters-own-pki.md) is about those files. Define one shell function and use it
for the rest of this act. Paste it again in any new terminal.

```bash
# [mac]
CP=netlab-control-plane
etcd() {
  kubectl -n kube-system exec etcd-$CP -- etcdctl \
    --cacert /etc/kubernetes/pki/etcd/ca.crt \
    --cert   /etc/kubernetes/pki/etcd/server.crt \
    --key    /etc/kubernetes/pki/etcd/server.key "$@"
}
```

It is a function, not a variable, because of `zsh`, the default shell on macOS. `zsh` does not
split an unquoted variable into words, so `$ETCD get …` would arrive as one long file name.

> **Predict first —** you have typed `kubectl -n <namespace> get <kind> <name>` all through Act V.
> Guess the exact key for `db-0`.

`--prefix` asks for every key starting with `/registry`, and `--keys-only` prints names without
values. The `grep` keeps the answer to one screen:

```bash
# [mac]
etcd get /registry --prefix --keys-only | grep -E '^/registry/(pods/default|services|endpointslices/default|minions)/'
```

```
/registry/endpointslices/default/kubernetes
/registry/minions/netlab-control-plane
/registry/minions/netlab-worker
/registry/pods/default/db-0
/registry/services/endpoints/default/kubernetes
/registry/services/endpoints/kube-system/kube-dns
/registry/services/specs/default/kubernetes
/registry/services/specs/kube-system/kube-dns
```

**`/registry/<kind>/<namespace>/<name>`.** The same three words you type, kind first, with the kind
in its plural form. Two exceptions show up in the list:

- `services/endpoints/…` is the older **Endpoints** object. The **EndpointSlice** Act V showed you
  does the same job and has its own key, `endpointslices/…`. Two objects, one job.
- Nodes live under `/registry/minions/`, an old name for a node that the store still uses.

Count the whole tree. `grep -c .` counts the lines that are not empty:

```bash
# [mac]
etcd get /registry --prefix --keys-only | grep -c .
```

```
332
```

About three hundred keys on this idle two-node cluster. That is the *entire* cluster: every Pod,
Service, Secret, Node and permission. There is no second copy anywhere.

Now read the value of one key. `--print-value-only` drops the key line. The value is binary, so
`tr` turns every unprintable byte into a dot, and `LC_ALL=C` makes `tr` treat the input as bytes
rather than text.

```bash
# [mac]
etcd get /registry/pods/default/db-0 --print-value-only | head -c 160 | LC_ALL=C tr -c '[:print:]' '.'; echo
etcd get /registry/pods/default/db-0 --print-value-only | wc -c
kubectl get pod db-0 -o yaml | wc -c
```

```
k8s.....v1..Pod........db-0....default".*$6bd39783-e524-4d62-b51a-54021a2b7e4e2.8.B.........Z...run..db-0......kubectl-run..Update..v1".........2.FieldsV1:.....
    2714
    3276
```

There is `kubectl-run`, the word the node's disk did not have. The record is **protobuf**, a compact
binary encoding, and it is 2,714 bytes. The YAML is 3,276. **YAML is a rendering.** The API server
decodes the stored bytes and prints whichever format you ask for. `-o yaml` and `-o json` are two
views of one record.

### Can you watch a write happen?

`etcdctl` can **watch** a key: it prints each change to that key as it happens. In etcd there are
only two kinds of change. `PUT` means *the key was written*, whatever request caused it: `kubectl
label` sends a PATCH, and etcd still records a `PUT`. `DELETE` means the key is gone.

> **Predict first —** you watch `/registry/pods/default/db-0`, then run
> `kubectl label pod db-0 tier=primary`. How many writes reach etcd? And who makes them?

Start the watch in the background, writing to a file. `&` runs it in the background; your shell
prints a line like `[1] 12345` for it. `>|` overwrites the file even when your shell is set to
refuse (zsh's `noclobber`).

```bash
# [mac]
etcd watch /registry/pods/default/db-0 >| $TMPDIR/watch.txt &
sleep 2
kubectl label pod db-0 tier=primary
sleep 2; grep -a -E '^(PUT|DELETE)$' $TMPDIR/watch.txt
```

Each event is a `PUT` or `DELETE` line, then the key, then the binary value. The `grep` keeps the
first line of each: `-a` reads a binary file as text, `-E` allows `|` for "or". The `sleep`s give the
watch time to connect.

```
pod/db-0 labeled
PUT
```

One `PUT`. You changed an object with `kubectl`, and the write landed in etcd. `kubectl` talks to
the API server, the API server writes etcd, and no other component stores anything.

Now delete the Pod, with the watch still running:

```bash
# [mac]
kubectl delete pod db-0 --wait=false
sleep 5; grep -a -E '^(PUT|DELETE)$' $TMPDIR/watch.txt
kill %1
```

`--wait=false` returns at once instead of waiting for the Pod to go. `kill %1` stops the background
watch, and your shell prints a line saying it was terminated.

```
pod "db-0" deleted from default namespace
PUT
PUT
PUT
PUT
PUT
DELETE
```

The first `PUT` is your label. Then **four more `PUT`s** before the `DELETE`. Your delete did not
remove the key: it made the API server stamp a deletion time on the Pod, the first of the four. The
kubelet on `netlab-worker` saw the stamp, stopped the container and reported the Pod's status: the
rest. Only then did the key go.

The kubelet never touched etcd. It watches the API server and writes back through it. **Other
components watch this store, through the API server, and write to it.** Act V called that loop
**reconciliation** ([Gateway API](../act-05-kubernetes/06b-gateway-api.md)); this is its other end.
There is no message bus and no direct call between components: they coordinate through this one
tree.

<!-- figure -->

```
   ACT I                              ACT VI
   /proc/net/tcp                      /api/v1/namespaces/default/pods/db-0
      |  read()                          |  GET
      v                                  v
   +----------+                       +------------+
   |   VFS    |  one set of ops       | API server |  one set of verbs
   +----+-----+                       +-----+------+  GET/PUT/DELETE, and watch
        |                                   |
   procfs runs a function             etcd stores the bytes
   over live kernel state             /registry/<kind>/<ns>/<name>
        |                                   |
   nothing is stored                  protobuf; YAML is a rendering

   the file is an INTERFACE, both times.
```

### What did that write pass through on the way in?

Between pressing return and the `PUT` arriving, the request walked a fixed line of stages. Each
stage can refuse it, and **each refusal reads differently**. Five requests show five stages.

> **Predict first —** you `curl` the API server with no credential, then with a wrong one. Same
> status code both times? If not, which gets which?

```bash
# [mac]
SRV=$(kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}')
curl -sk -o /dev/null -w 'no header:  HTTP %{http_code}\n' "$SRV/api/v1/namespaces/default/pods"
curl -sk -o /dev/null -w 'bad token:  HTTP %{http_code}\n' \
     -H 'Authorization: Bearer not-a-real-token' "$SRV/api/v1/namespaces/default/pods"
curl -sk "$SRV/api/v1/namespaces/default/pods" | grep '"message"'
curl -sk -H 'Authorization: Bearer not-a-real-token' \
     "$SRV/api/v1/namespaces/default/pods" | grep '"message"'
```

`--minify` keeps only the cluster you are using, so the jsonpath finds its address. `-s` hides
progress, `-k` skips checking the server's certificate (lesson 04 explains it), `-o /dev/null`
throws the body away, and `-w` prints the status code.

```
no header:  HTTP 403
bad token:  HTTP 401
  "message": "pods is forbidden: User \"system:anonymous\" cannot list resource \"pods\" in API group \"\" in the namespace \"default\"",
  "message": "Unauthorized",
```

No credential is not "no identity". It **is** an identity, called `system:anonymous`. That request
got a name, and was then refused for what the name may do. The bad token never got a name at all.

Now two broken Pods. The first misspells a field name, the second puts a nonsense value in a real
field:

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata: {name: typo}
spec:
  contaners: [{name: c, image: busybox:1.36}]
EOF
kubectl apply -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata: {name: badport}
spec:
  containers: [{name: c, image: busybox:1.36, ports: [{containerPort: 99999}]}]
EOF
```

```
Error from server (BadRequest): error when creating "STDIN": Pod in version "v1" cannot be handled as a Pod: strict decoding error: unknown field "spec.contaners"
The Pod "badport" is invalid: spec.containers[0].ports[0].containerPort: Invalid value: 99999: must be between 1 and 65535, inclusive
```

`contaners` never became a Pod. `badport` did, and makes no sense.

The fifth request is not refused. `--restart=Never` makes a Pod that runs once and stops:

```bash
# [mac]
kubectl run w0 --image=busybox:1.36 --restart=Never --command -- sh -c 'echo hi'
sleep 3
kubectl get pod w0 -o jsonpath='serviceAccount: {.spec.serviceAccountName}{"\n"}volume: {.spec.volumes[0].name}{"\n"}'
```

```
serviceAccount: default
volume: kube-api-access-vwxck
```

**Your command mentioned neither.** A ServiceAccount is the identity a Pod runs as. On the way in,
something gave this Pod one and mounted a credential for it. So the stored object is not the object
you sent.

Line the five up and the pipeline draws itself. Every write passes through these, in order:

<!-- figure -->

```
   your request
     |
     v  AUTHENTICATION       who are you?
     v  AUTHORIZATION        may you do this?
     v  DECODE (strict)      are these real fields?
     v  MUTATING admission   edit the object         (added the ServiceAccount, above)
     v  OBJECT validation    does it make sense?
     v  VALIDATING admission may it exist?
     |
     v  PERSISTED to etcd    the PUT you watched arrive
```

A request that dies at one stage never reaches the next. So **the wording of the error tells you
which stage stopped it**:

| The error says | Stage that refused |
|---|---|
| `Unauthorized` (401), no user named | authentication |
| `User "…" cannot <verb> …` (403) | authorization |
| `unknown field` | decode |
| `is invalid` | object validation |
| 403 that names a policy or webhook | validating admission ([Act X](../act-10-cluster-security/04-deciding-before-it-exists.md)) |

The two admission stages are **admission control**, built for a cluster's operator to add checks
to. [Act X](../act-10-cluster-security/04-deciding-before-it-exists.md) writes one.

### Tear down

`typo` and `badport` were never created. Remove the rest:

```bash
# [mac]
kubectl delete pod w0 --wait=false
rm $TMPDIR/watch.txt
kubectl get all
```

```
pod "w0" deleted from default namespace
NAME                 TYPE        CLUSTER-IP   EXTERNAL-IP   PORT(S)   AGE
service/kubernetes   ClusterIP   10.96.0.1    <none>        443/TCP   5d
```

> **Check yourself —** back to your colleague's nightly `kubectl get all -A -o yaml > backup.yaml`.
> What does it capture, and what does it miss?

<details>
<summary>Answer</summary>

It captures a rendering of a small part of the tree. `get all` is a short list of common kinds, not
everything. On this cluster `kubectl get all -A -o name | wc -l` prints `19`, against about `330`
keys in etcd. Secrets, ConfigMaps, ServiceAccounts, permissions and every CRD's objects are
missing.

Even that does not come back the same. Every object created gets a new `uid`, and objects point
at each other by `uid` (Act V's ownerReferences), so restored references point at nothing.

Backing up the cluster means a snapshot of etcd itself. [Lesson 05](05-etcd-backup-and-restore.md)
takes one.

</details>

> **You understand this when you can** say why a Pod's document is not on the disk of the node that
> runs it; say what the API server reads its answers from, and why YAML is a rendering; say who made
> the writes a watch showed you; and, given a rejected `apply`, name the stage from the wording
> alone.

**New words:** etcd · watch · protobuf · admission control

**Where you are now** — The cluster is one store (about three hundred keys here), reached only
through the API server, and every write passes six stages on the way in. One store is also one point
of failure: anyone with the three files in `/etc/kubernetes/pki/etcd/` can read every key, Secrets
included. Next: other components write to that store, so where do they run? You have never seen the
API server as a *process*.

---

↑ **[Act VI overview](README.md)** · Next: **[Static pods — where the control plane lives](02-static-pods.md)** →
