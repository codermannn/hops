# A shell on the node — debug profiles

Every node question in this act was answered with `docker exec -it netlab-worker bash`: you were root on the node, with all its tools. That's a kind convenience. On a real cluster (EKS, GKE, AKS) the nodes are machines you often can't log in to. Lesson 03b used the alternative once: `kubectl debug node/…`, which starts a Pod on the node for you.

Is that Pod as good as being root on the node?

```mermaid
flowchart LR
  YOU["your Mac"] -- "kubectl debug node/…" --> D["a debug Pod"]
  subgraph N["node: netlab-worker"]
    D
    T["node's routes, iptables,<br/>conntrack, files"]
  end
  D -. "how much can it see?" .-> T
  classDef here stroke-width:3px;
  class D here;
```

*This lesson: a Pod on the node, and how much of the node it gets.*

### By hand: root on the node

The baseline to compare against. In kind, `docker exec` really is root on the node:

```bash
# [mac]
docker exec netlab-worker sh -c "iptables-save -t nat | grep -c '^-A KUBE'; conntrack -C"
```

```
34
18
```

34 kube-proxy rules (lesson 04) and 18 tracked connections. (`conntrack -C` counts the entries.) That's what a node shell should be able to see.

### The cluster's way, with the default profile

> **Predict first —** `kubectl debug node/…` gives you a root shell on the node. Will it be able to read the iptables rules and the conntrack table, as `docker exec` did?

```bash
# [mac]
kubectl debug node/netlab-worker -it --image=nicolaka/netshoot
```

It prints `Creating debugging pod node-debugger-netlab-worker-…` and a prompt. The node's whole filesystem is mounted at `/host`, and `chroot /host <command>` runs a command with `/host` as its root, as if on the node itself:

```bash
# [pod: node debug, default profile]
ip route | head -2
chroot /host crictl ps --name kube-proxy
chroot /host iptables-save -t nat | head -1
conntrack -C
```

```
default via 172.19.0.1 dev eth0
10.244.0.0/24 via 172.19.0.3 dev eth0

CONTAINER           IMAGE               CREATED             STATE               NAME
ca3bf8eccf6db       01ad784c02283       About an hour ago   Running             kube-proxy

iptables-save v1.8.11 (nf_tables): Could not fetch rule set generation id: Permission denied (you must be root)

conntrack v1.4.9 (conntrack-tools): Operation failed: sorry, you must be root or get CAP_NET_ADMIN capability to do this
```

Some of it works:

- **The node's routes:** the Pod shares the node's network namespace (it's a hostNetwork Pod, lesson 03).
- **The node's containers:** `chroot /host` runs the node's own `crictl`.

But iptables and conntrack say "you must be root" to a shell that *is* root. Lesson 08b explains the riddle: a container's root starts with only 14 of Linux's capabilities, and changing or reading the network's tables needs one that isn't among them, `NET_ADMIN`. For a node shell, the default profile, `general`, adds nothing to those 14. (For an ephemeral container, it added `SYS_PTRACE`. The table below has both.) `docker exec` gave you full root; this gives you less.

Type `exit`. The profile named after the job is `netadmin`:

```bash
# [mac]
kubectl debug node/netlab-worker -it --profile=netadmin --image=nicolaka/netshoot
```

```bash
# [pod: node debug, netadmin]
iptables-save -t nat | grep -c '^-A KUBE'
conntrack -C
ls /host
```

```
34
20
ls: /host: No such file or directory
```

The same 34 rules as root on the node, and about the same number of connections (they come and go by the second), read with netshoot's own tools in the node's network namespace. But no `/host` this time. `netadmin` also adds `NET_RAW`, the capability to send and capture raw packets, which is what `tcpdump` needs. Type `exit`.

`--profile=sysadmin` gives both `/host` and the network tables, and everything else: **privileged** means every capability, plus access to all the node's hardware devices (disks, terminals), nothing held back. Use the narrowest profile that does the job.

### What each profile gives

> **Predict first —** `baseline` sounds like a sensible middle setting. What will a `baseline` node shell see of the node?

```bash
# [mac]
kubectl debug node/netlab-worker -it --profile=baseline --image=nicolaka/netshoot
```

```bash
# [pod: node debug, baseline]
hostname
ip route | head -2
ls /host
```

```
node-debugger-netlab-worker-4sqss

default via 10.244.1.1 dev eth0
10.244.1.0/24 via 10.244.1.1 dev eth0 src 10.244.1.76

ls: /host: No such file or directory
```

Nothing of the node. Its own hostname, a Pod's routes (via `10.244.1.1`, lesson 03), a Pod address, and no `/host`. It's an ordinary Pod that happens to run on the node. Type `exit`.

Each profile is a preset that `kubectl debug` writes into the debug Pod's spec. These are measured from the specs it generated, for both kinds of debugging:

| `--profile` | debugging a Pod (lessons 08b, 08c) | a `node/` shell (this lesson) |
|---|---|---|
| `general` (default) | adds `SYS_PTRACE` | node's network, processes and IPC; node's files at `/host`; no extra capabilities |
| `baseline` | the container defaults | **none** of the node's namespaces, no `/host` |
| `restricted` | drops **every** capability, must not run as root | **none** of the node's namespaces, no `/host` |
| `netadmin` | adds `NET_ADMIN`, `NET_RAW` | node's namespaces; adds `NET_ADMIN`, `NET_RAW`; no `/host` |
| `sysadmin` | privileged | node's namespaces; `/host`; privileged |

("The container defaults" are lesson 08b's 14 capabilities.) A `node/` shell under `baseline` or `restricted` shares none of the node's Linux namespaces, as you just saw. Those two profiles exist for something else: debugging Pods in Kubernetes namespaces that enforce strict security rules, which gets its own lesson after Act X.

### Tear it down

Every `kubectl debug node/…` leaves its Pod behind after you `exit`, one per command you ran:

```bash
# [mac]
kubectl get pods | grep node-debugger
kubectl delete $(kubectl get pods -o name | grep node-debugger)
```

### Which tool, when

The three lessons, side by side:

| Symptom | Use | Why not the others |
|---|---|---|
| A running app's image has no tools, and you need its network or processes | **ephemeral container**, `--target=<app>` (08b) | a copy has a new IP and none of the live state; a node shell is in the node's network, not the Pod's |
| You need the app's files as they are now | **ephemeral container** (default profile): `/proc/1/root/` | a copy starts fresh from the image |
| The Pod crash-loops, so there's nothing to attach to | **copy** with a new command or `--set-image` (08c) | `--target` needs a running container to join |
| You want to try a change to the spec (image, command) | **copy** | an ephemeral container can't change the app's spec |
| The question is about the node: routes, iptables, conntrack, other Pods' containers | **node shell**, `--profile=netadmin` (or `sysadmin` for `/host` too) | a Pod's own namespace can't see the node's tables |
| "Why can't *this* Pod reach X?" | **ephemeral container** | a copy has a new IP and no labels, so policies treat it differently |

> **Check yourself —** you need the node's conntrack table, and nothing else. Which profile, and why not the default or `sysadmin`?

<details>
<summary>Answer</summary>

`netadmin`. Reading conntrack needs `NET_ADMIN` in the node's network namespace, and `netadmin` gives exactly that. The default, `general`, is in the node's network namespace but adds no capabilities, so conntrack says "must be root or get CAP_NET_ADMIN". `sysadmin` works too, but it's privileged: every capability and every device, much more than the job needs.

</details>

> **You understand this when you can** compare a `kubectl debug node/…` shell with root on the node, say why `general` can read the node's routes but not its iptables or conntrack, pick the narrowest profile that can, and say what a `baseline` node shell is missing. Pick the right one of the three `kubectl debug` tools for a symptom, and clean up the leftover debug Pods.

**New words:** `/host` and `chroot` · privileged

**Where you are now** — You have the five questions and three ways to look anywhere: beside an app, in a copy, or on its node. Next, use them together on a real failure, from nothing but a ticket.

---

← Prev: **[A copy of the Pod](08c-debug-copy.md)** · ↑ **[Act V overview](README.md)** · Next: **[The method in action — a worked failure](09-debugging-walkthrough.md)** →
