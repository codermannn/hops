# Network Policy — a filter table someone else has to enforce

Lesson 03b found that the Pod network is flat: every Pod can reach every other Pod, in any namespace, on any port. That's convenient, and in production it's frightening. If one Pod is broken into, it can dial everything, the database included. You want a firewall: `api` should accept connections from `web`, and from nothing else.

Act IV 03 gave you a firewall, iptables filter rules. This lesson tries them first, finds where they break, and then meets the Kubernetes object for the job. Then it asks who, on the node, actually enforces it.

```mermaid
flowchart LR
  W["Pod web"] -- "allowed" --> A["Pod api"]
  O["Pod other"] -. "blocked?" .-> A
  E["something on the node<br/>decides"] -.- A
  classDef here stroke-width:3px;
  class E here;
```

*This lesson: a firewall rule for Pods, and who enforces it.*

![No trusted interior: every party authenticates for every request](../../illustrations/07-security/zero-trust-networking.svg)

### Three Pods

`api` is the agnhost server. The two clients are netshoot Pods, each with a **label** (lesson 01b) saying what it is. `--labels` sets them:

```bash
# [mac]
kubectl create deployment api --image=registry.k8s.io/e2e-test-images/agnhost:2.53 -- /agnhost netexec --http-port=8080
kubectl run web   --labels=app=web   --image=nicolaka/netshoot -- sleep infinity
kubectl run other --labels=app=other --image=nicolaka/netshoot -- sleep infinity
kubectl rollout status deployment api
kubectl wait --for=condition=Ready pod/web pod/other
kubectl get pods -o wide --show-labels
```

```
NAME                   READY   STATUS    RESTARTS   AGE   IP            NODE            …   LABELS
api-86b79696fd-vvrjl   1/1     Running   0          10s   10.244.1.93   netlab-worker   …   app=api,pod-template-hash=86b79696fd
other                  1/1     Running   0          10s   10.244.1.95   netlab-worker   …   app=other
web                    1/1     Running   0          10s   10.244.1.94   netlab-worker   …   app=web
```

Save `api`'s address on your Mac, then call it from both clients:

```bash
# [mac]
API=$(kubectl get pods -l app=api -o jsonpath='{.items[0].status.podIP}'); echo $API
for c in web other; do kubectl exec $c -- curl -s -o /dev/null -m 4 http://$API:8080/hostname; echo "$c: exit $?"; done
```

```
10.244.1.93
web: exit 0
other: exit 0
```

Both get in. `exit 0` means `curl` succeeded.

### Try it by hand: a rule on the node

All three Pods are on the worker, and lesson 03 showed that every packet between them is routed through the node. So the node's `FORWARD` chain (Act IV 03) sees `other` → `api`. Drop it there. Open a node shell in a second terminal:

```bash
# [mac] — second terminal
docker exec -it netlab-worker bash
```

```bash
# [node]
iptables -I FORWARD -s 10.244.1.95 -d 10.244.1.93 -p tcp --dport 8080 -j DROP     # other's IP, api's IP
```

```bash
# [mac]
for c in web other; do kubectl exec $c -- curl -s -o /dev/null -m 4 http://$API:8080/hostname; echo "$c: exit $?"; done
```

```
web: exit 0
command terminated with exit code 28
other: exit 28
```

It works. `28` is curl's "timed out". Now do what Kubernetes does all the time, and replace the Pod:

> **Predict first —** you delete `other` and start it again with the same name and label. Does your rule still block it?

```bash
# [mac]
kubectl delete pod other
kubectl run other --labels=app=other --image=nicolaka/netshoot -- sleep infinity
kubectl wait --for=condition=Ready pod/other
kubectl get pod other -o wide
kubectl exec other -- curl -s -o /dev/null -m 4 http://$API:8080/hostname; echo "exit $?"
```

```
NAME    READY   STATUS    RESTARTS   AGE   IP            NODE
other   1/1     Running   0          3s    10.244.1.96   netlab-worker

exit 0
```

The new `other` is at `.96`, your rule names `.95`, so it gets straight in. A rule written in addresses is wrong the moment a Pod is replaced, which lesson 01b showed happens all the time. And `api` might move to another node, which would need the rule there too. What you mean is "Pods labelled `app=web` may reach Pods labelled `app=api`", and that has no address in it at all. Remove your rule:

```bash
# [node]
iptables -D FORWARD -s 10.244.1.95 -d 10.244.1.93 -p tcp --dport 8080 -j DROP
```

### The Kubernetes way: a NetworkPolicy

A **NetworkPolicy** is that sentence as an object. It picks Pods by label, and says what traffic they accept:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allows-web
spec:
  podSelector:                       # WHO this policy applies to
    matchLabels: { app: api }
  policyTypes: [ Ingress ]           # WHICH direction it governs: Ingress = traffic coming in
  ingress:                           # WHAT is allowed in (everything else is not)
    - from:
        - podSelector:
            matchLabels: { app: web }
      ports:
        - port: 8080
```

(Note that this "ingress" just means *incoming traffic*, nothing to do with lesson 06's Ingress object.) `podSelector` is the label matching you met in [the Services lesson](04-services.md), doing a different job: there it chose which Pods a Service sends traffic *to*, here it chooses which Pods a rule applies *to*. Not one IP address appears anywhere in the document. That is the entire design.

> **Predict first —** you apply it. What do `web` and `other` get now? And if `other` is replaced again, does the answer change?

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allows-web
spec:
  podSelector:
    matchLabels: { app: api }
  policyTypes: [ Ingress ]
  ingress:
    - from:
        - podSelector:
            matchLabels: { app: web }
      ports:
        - port: 8080
EOF
for c in web other; do kubectl exec $c -- curl -s -o /dev/null -m 4 http://$API:8080/hostname; echo "$c: exit $?"; done
```

```
web: exit 0
command terminated with exit code 28
other: exit 28
```

For `other`, that's **before: exit 0 / after: exit 28**, while `web` still gets in. Replace `other` as many times as you like: its label is still `app=other`, so it stays out. The rule follows labels, whatever address a Pod has today.

Three rules about how policies behave, because each one catches people:

- **A Pod no policy selects accepts everything.** Once *any* policy selects a Pod for `Ingress`, it switches to "deny unless allowed", and only what's listed gets in. So a policy with `policyTypes: [ Ingress ]` and no `ingress:` list at all means "let nothing in". That's how you write a default-deny on purpose, and how people write one by accident.
- **`podSelector: {}` selects every Pod in the namespace**, not none. Empty means "no conditions", so everything matches.
- **Policies add up.** Several may select the same Pod, and it accepts everything any of them allows. There's no order and no "deny" rule to write: you deny by not allowing.

### Why a timeout, not a refusal?

`other` got exit 28, a timeout. Not a `403` from the app, and not an instant "connection refused" like lesson 04's empty Service. The policy drops `other`'s first packet, the SYN, on the node, and sends nothing back. So `curl` keeps waiting for an answer that never comes, until its own time limit, and `api` never learns anyone called.

> **Check yourself —** a request between two Pods times out, and the server logs nothing at all. Does that mean the server is broken?

<details>
<summary>Answer</summary>

No. It's a sign the request never *arrived*. The policy drops the very first packet, the SYN, on the node, before it reaches the app. Nothing sends an error back, so the caller waits until it gives up, and the app never knows anyone called. A `403` would mean the app saw the request and refused it. Silence, with everything else healthy, points at the layer below: often a NetworkPolicy.

</details>

### Where does the decision actually get made?

Something on the node dropped `other`'s SYN. Go and find it. Your by-hand rule went into `FORWARD`, so look there, and in the other place firewall rules live, nftables (Act IV 03b):

```bash
# [node]
iptables -S FORWARD | grep -c 10.244.1.93       # any rule naming api?
nft list tables
```

```
0
table ip nat
table ip mangle
table ip filter
table ip6 mangle
table ip6 nat
table ip6 filter
table inet kindnet-network-policies
```

No iptables rule mentions `api`. But there's an nftables table nobody has mentioned yet. Read it:

```bash
# [node]
nft list table inet kindnet-network-policies
```

```
table inet kindnet-network-policies {
	set podips-v4 {
		type ipv4_addr
		elements = { 10.244.1.93 }
	}
	…
	chain postrouting {
		type filter hook postrouting priority srcnat - 5; policy accept;
		udp dport 53 accept
		…
		meta skuid 0 counter packets 225 bytes 22986 accept
		ct label 28 ct state established,related counter packets 9 bytes 701 accept
		ip saddr @podips-v4 queue flags bypass to 101
		ip daddr @podips-v4 queue flags bypass to 101
		…
		ct label set 28
	}

	chain input {
		type filter hook input priority srcnat + 1; policy accept;
		iifname "lo" accept
		ip saddr @podips-v4 ct state new queue flags bypass to 101
		…
	}

	chain prerouting {
		type filter hook prerouting priority dstnat + 5; policy accept;
		meta l4proto != udp accept
		udp dport != 53 accept
		ip saddr @podips-v4 queue flags bypass to 101
		…
	}
}
```

(IPv6 lines trimmed with `…`.) Read what is *not* there. **No rule mentions a policy, a label or a port.** There's no translated copy of your YAML anywhere. What there is:

- **`set podips-v4`**: a list of addresses, holding exactly one, `10.244.1.93`, which is `api`. These are the Pods some policy selects. A set is why a new Pod doesn't mean rewriting rules: kindnet adds one element.
- **`ct state established,related accept`**: decide once per *connection*, not per packet. That's the connection tracker from Act III 02b again.
- **`queue flags bypass to 101`**: for any packet to or from a selected Pod, *stop, hand this packet to whoever is listening on queue 101, and do what they say*.
- `prerouting` checks only DNS (UDP port 53), and `postrouting` skips DNS, so each packet is still checked once. kindnet's code says why: it works around a Linux kernel bug where DNS packets raced the connection tracker.

So who is listening on queue 101?

```bash
# [node]
cat /proc/net/netfilter/nfnetlink_queue
pgrep -a kindnetd
```

```
  101 2535397287     0 2   128     0     0       60  1
461 /bin/kindnetd
```

Column one is the queue number. Column two is the listener's **port ID**, a number the kernel gives the socket listening on the queue. It isn't a process ID, so the file doesn't say *which* program listens. The suspect is `kindnetd`, the kindnet Pod's program, running as an ordinary process with PID `461`. The next section proves it: kill that PID, and the queue's listener disappears. So on this cluster a NetworkPolicy isn't decided by a kernel rule at all. The kernel's rule says *ask someone*, and a program in userspace answers.

Other CNI plugins decide in other places:

| CNI plugin | Where the decision is made | What to read |
|---|---|---|
| Calico | iptables chains named `cali-*`: Act IV's filter rules, generated from your policies | `iptables-save \| grep cali` |
| Cilium | an eBPF program, a small program loaded into the kernel's packet path (the optional lesson 04b goes deeper); no chains at all | `cilium endpoint list`, `cilium monitor` |
| **kindnet** (your lab) | **a userspace program**: nftables queues the packet out and takes a verdict back | `nft list table inet kindnet-network-policies`, `/proc/net/netfilter/nfnetlink_queue` |

Only the first is literally "iptables with a YAML front end". So the honest sentence is: **a NetworkPolicy is intent, and something else, somewhere else, decides.** (The `cilium` commands need a Cilium node, which [Act X 09](../act-10-cluster-security/09-encryption-between-pods.md) builds. For nftables' grammar, see [Act IV 03](../act-04-one-pretends-many/03-iptables-and-nat.md) and its [reference page](../../reference/tools/nft.md).)

### Does your cluster enforce at all?

Kubernetes stores the policy. It doesn't enforce it. If the CNI plugin ignores NetworkPolicy, `kubectl apply` still succeeds, `kubectl get networkpolicy` still lists it, and nothing is blocked. There's no error and no status field that admits it.

- Calico and Cilium enforce.
- Flannel never has.
- kindnet didn't until **kind v0.24** (August 2024) built the `kube-network-policies` project into `kindnetd`. So two people running "a default kind cluster" can get different answers, depending on when they installed it.

So never assume: measure, as you just did. A policy that blocks nothing looks exactly like a policy that's working until you send a packet that should die. The `before: exit 0 / after: exit 28` pair is the only proof that a policy engine exists. If the second number had been `0`, nothing below would be real on your cluster. (Lesson 03b's optional second cluster, with Calico, is the fix.)

### What happens when the decision-maker dies?

You just found that the verdict comes from **a process**. Processes crash.

> **Predict first —** `kindnetd` is killed while your policy is in force. The nftables rules it wrote stay loaded in the kernel. Does `other` keep timing out, start getting in, or does *all* Pod traffic on the node stop?

Kill it by its process ID (the `461` above; use yours):

```bash
# [node]
pgrep kindnetd                                    # note the PID
kill -9 461                                       # yours
cat /proc/net/netfilter/nfnetlink_queue           # who holds queue 101 now?
nft list tables | grep kindnet                    # are the rules still loaded?
```

```
461

table inet kindnet-network-policies
```

The queue file printed nothing: nobody is listening on 101. The table is still there. Now, quickly, from your Mac:

```bash
# [mac]
kubectl get networkpolicy
kubectl exec other -- curl -s -o /dev/null -m 4 http://$API:8080/hostname; echo "exit $?"
```

```
NAME             POD-SELECTOR   AGE
api-allows-web   app=api        2m

exit 0
```

**`other` got in.** The policy is still there, the rules are still loaded, and the traffic it forbids flows. The answer was in a word you already read: `queue flags bypass`. Without `bypass`, a queue with nobody listening drops everything, and every selected Pod would go dark. With it, a queue with nobody listening **lets the packet through**. So the failure isn't an outage. It's a firewall that is silently off.

`kindnet` is a DaemonSet, so the kubelet restarts it. Wait until queue 101 has a listener again (this loop checks every second):

```bash
# [node]
until grep -q . /proc/net/netfilter/nfnetlink_queue; do sleep 1; done
cat /proc/net/netfilter/nfnetlink_queue
pgrep -a kindnetd
```

```
  101 2958165988     0 2   128     0     0        0  1
69517 /bin/kindnetd
```

(Why `grep -q .` and not the shell's "file is not empty" test? `/proc` files always look empty to that test, because their contents are produced when you read them: Act I's procfs.) The same queue number, a **different** port ID (the new program's socket), and a new `kindnetd` PID: a new `kindnetd` doing the same job. That's the proof that `kindnetd` was the listener. On your Mac:

```bash
# [mac]
kubectl -n kube-system get pods -l app=kindnet
kubectl exec other -- curl -s -o /dev/null -m 4 http://$API:8080/hostname; echo "exit $?"
```

```
NAME            READY   STATUS    RESTARTS     AGE
kindnet-2xbpn   1/1     Running   0            3d
kindnet-qwlkv   1/1     Running   1 (4s ago)   3d

command terminated with exit code 28
exit 28
```

Blocked again. Here it was back within about three seconds. That `RESTARTS 1` is the **only** record anywhere in the cluster of the window in which your policy wasn't enforced. Nothing warned you, and nothing alerted. And if `kindnetd` kept crashing, the kubelet would wait longer between restarts each time (lesson 01b's `CrashLoopBackOff`), so the gaps would grow: 10 seconds, then 20, then 40.

So ask this of any policy engine, before you need the answer: **when the program stops, does traffic stop, or does traffic flow?** Calico and Cilium leave their last decisions in the kernel, so with nothing running, existing rules keep being enforced (but go stale for new Pods). A design that asks a userspace program has to choose one of two bad options, and kindnet chose to keep traffic flowing.

**Clean up:**

```bash
# [mac]
kubectl delete networkpolicy api-allows-web
kubectl delete deployment api
kubectl delete pod web other
```

Type `exit` in the node shell.

> **Check yourself —** a policy allows `app=web` into `app=api`. A teammate deletes and recreates the `web` Pod, which gets a new IP. Do they need to change the policy? And who on the node has to notice the change?

<details>
<summary>Answer</summary>

No change to the policy: it names labels, and the new Pod has the same label. What has to notice is the CNI plugin's policy agent, `kindnetd` here. It watches Pods and policies, and keeps its kernel state (the `podips-v4` set) and its own decisions in line with whoever carries which label right now. If it isn't running, nothing is noticing, and on kindnet, nothing is blocked either.

</details>

> **You understand this when you can** show why an iptables rule naming a Pod's IP breaks when the Pod is replaced, write a NetworkPolicy that lets one label in and keeps another out, and measure it (`exit 0`, then `exit 28`). Explain why a blocked call times out rather than getting a 403, find on your own node where the decision is made and the file that proves it, and say what happens to forbidden traffic when the policy program stops.

**New words:** NetworkPolicy · ingress / egress (traffic in / out) · default-deny · netfilter queue

**Go deeper (optional):** [The four shapes of a NetworkPolicy](07b-policy-shapes.md): policies across namespaces, the one hyphen that turns AND into OR, address ranges, and the egress rule that breaks DNS.

**Where you are now** — You've now built, by hand and then with Kubernetes, every piece between a Pod's `write()` and another Pod's `read()`: the Pod, its cable, the route between nodes, the Service rules, the name, the front door and the firewall. When a call fails, any one of them could be the cause. In what order should you check them?

---

← Prev: **[Ingress — the front door](06-ingress.md)** · ↑ **[Act V overview](README.md)** · Next: **[The debugging method](08-debugging.md)** →
