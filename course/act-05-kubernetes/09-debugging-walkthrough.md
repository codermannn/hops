# The method in action — a worked failure

The five questions in [the debugging method](08-debugging.md) are the reference card. Here the method solves a bug you deploy yourself, from a ticket, with every command and its real output. Watch the discipline pay off. Once the fault turns up, the walk carries on anyway, because the good habit is *confirming the later steps are healthy* too, so you know there isn't a second problem hiding.

### Break it

Run this setup block, and don't read it closely, since the point is to find the fault from the outside. It makes a `database` in one namespace and a `frontend` in another that keeps trying to reach it. The frontend reads where the database is from a setting, `DB_HOST`:

```bash
# [mac]
kubectl create namespace data
kubectl create namespace app
kubectl -n data create deployment database --image=registry.k8s.io/e2e-test-images/agnhost:2.53 -- /agnhost netexec --http-port=5432
kubectl -n data expose deployment database --port=5432
kubectl -n app create deployment frontend --image=registry.k8s.io/e2e-test-images/agnhost:2.53 -- \
  sh -c 'while true; do /agnhost connect $DB_HOST:5432 --timeout=3s && echo "connected to $DB_HOST"; sleep 5; done'
kubectl -n app set env deployment/frontend DB_HOST=database
kubectl -n data rollout status deployment database
kubectl -n app rollout status deployment frontend
```

The ticket:

> **The frontend in namespace `app` can't reach the database in namespace `data`.** Its log:

```bash
# [mac]
kubectl -n app logs deploy/frontend --tail=2
```

```
DNS: lookup database on 10.96.0.10:53: no such host
DNS: lookup database on 10.96.0.10:53: no such host
```

(If you see a line from a Pod that's shutting down, wait a few seconds and ask again.)

> **Predict first —** five layers could be at fault (name, route, rules, TCP, the app). Which do you bet on, and which single command would you run first to confirm it?

The message names DNS, which is a strong hint. But error messages are often vague or misleading, so run the method from the top anyway.

### Get a shell beside the app

The frontend's image has no `dig` or `tcpdump`. `kubectl debug` adds a temporary container with your choice of image to the running Pod. It shares the Pod's network namespace, so it sees exactly what the app sees. ([Lesson 08b](08b-kubectl-debug.md) showed what it can and can't see.) `--target=agnhost` also lets it see the app's processes, and `--container=dbg` names it:

```bash
# [mac]
F=$(kubectl -n app get pods -l app=frontend -o name | head -1)
kubectl -n app debug $F -it --image=nicolaka/netshoot --target=agnhost --container=dbg
```

### Question 1 — Does the name resolve?

The app dials `database`, unqualified. Reproduce that lookup, showing every name the search list tries (lesson 05):

```bash
# [pod: dbg]
cat /etc/resolv.conf
dig +search +showsearch +noall +question +answer database
```

```
search app.svc.cluster.local svc.cluster.local cluster.local
nameserver 10.96.0.10
options ndots:5

;database.app.svc.cluster.local.	IN	A
;database.svc.cluster.local.	IN	A
;database.cluster.local.		IN	A
;database.			IN	A
```

**Broken.** Four questions and no answer. The search list starts with the Pod's own namespace, `app`, and the database is in `data`, so no name in the list can match. Check that the Service itself is fine under its proper name:

```bash
# [pod: dbg]
dig +search +noall +answer database.data
```

```
database.data.svc.cluster.local. 30 IN	A	10.96.2.207
```

There it is: the Service exists and has a ClusterIP, but only under its cross-namespace name. **Cause found at question 1: a short name used across namespaces.** The frontend must use `database.data`.

You could stop here. But a good debugger checks the later steps too, in case there's a second problem waiting behind the first. Carry on with the address that `database.data` gave you.

### Question 2 — Is there a route?

> **Predict first —** `10.96.2.207` is on no interface anywhere. What will `ip route get` say inside the Pod?

```bash
# [pod: dbg]
ip route get 10.96.2.207
```

```
10.96.2.207 via 10.244.1.1 dev eth0 src 10.244.1.103 uid 0
```

`via 10.244.1.1 dev eth0`: the default route, to the node end of the cable. Healthy. The rewrite to a real Pod address happens on the node, in `PREROUTING`, when the packet comes up the veth (lesson 04). The Pod only has to get it to the node.

### Question 3 — Is it rewritten, or dropped?

> **Predict first —** the Service is healthy. What should the node's `nat` table hold for `data/database`, and what would you see instead if it had no ready Pods?

```bash
# [mac] — a second terminal
docker exec netlab-worker sh -c "iptables-save -t nat | grep 'data/database' | grep -E 'KUBE-SERVICES|DNAT'"
kubectl -n data get endpointslice
kubectl get networkpolicy -A
```

```
-A KUBE-SEP-3EUMKHC32TDMBESK -p tcp -m comment --comment "data/database" -m tcp -j DNAT --to-destination 10.244.1.100:5432
-A KUBE-SERVICES -d 10.96.2.207/32 -p tcp -m comment --comment "data/database cluster IP" -m tcp --dport 5432 -j KUBE-SVC-BGMY42JBLOLODOJN

NAME             ADDRESSTYPE   PORTS   ENDPOINTS      AGE
database-nb5b7   IPv4          5432    10.244.1.100   45s

No resources found
```

A jump from `KUBE-SERVICES` and a `DNAT` to a ready Pod: a Service with endpoints. With no ready Pods, the `nat` lines would be gone and a `REJECT` would sit in the filter table instead, and the call would fail instantly. No NetworkPolicy anywhere. Clean.

### Question 4 — Does TCP connect?

Connect with the *correct* name, so DNS isn't in the way, and watch the handshake. `nc -z` connects and hangs up without sending anything:

```bash
# [pod: dbg]
tcpdump -ni eth0 -c 3 'tcp port 5432' &
nc -zv database.data 5432
```

```
Connection to database.data (10.96.2.207) 5432 port [tcp/postgresql] succeeded!
IP 10.244.1.103.41098 > 10.96.2.207.5432: Flags [S], seq 3506247791, …
IP 10.96.2.207.5432 > 10.244.1.103.41098: Flags [S.], seq 477084230, ack 3506247792, …
IP 10.244.1.103.41098 > 10.96.2.207.5432: Flags [.], ack 1, …
```

(`nc` calls port 5432 `postgresql`, its usual owner. Here it's agnhost.) SYN, SYN-ACK, ACK. TCP is clean.

### Question 5 — Is the app listening, and where?

> **Predict first —** question 4 got a SYN-ACK back from the database. Does that already prove the database listens on a reachable address, rather than `127.0.0.1`?

It does. A socket bound to `127.0.0.1` inside the database's Pod can't answer a SYN from another Pod: it would have got a RST, as in lesson 08. So this question is the one place in the walk that adds nothing new. Read it anyway; it costs one command, and it's the only one that shows the `127.0.0.1` trap when the handshake *does* fail:

```bash
# [mac]
P=$(docker exec netlab-worker crictl pods --namespace data --name database -q | head -1)
NS=$(docker exec netlab-worker crictl inspectp $P | grep -m1 /netns/ | sed 's#.*/netns/##; s#".*##')
docker exec netlab-worker ip netns exec $NS ss -tlnp
```

```
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      4096               *:5432            *:*    users:(("agnhost",pid=70918,fd=7))
```

Every address, port 5432. Healthy. Type `exit` to leave the debug shell.

### Fix it

Four of the five layers were healthy all along. The fault was at question 1 only: the frontend dialed the short name `database` from namespace `app`. Change the setting, not the network:

```bash
# [mac]
kubectl -n app set env deployment/frontend DB_HOST=database.data
kubectl -n app rollout status deployment frontend
sleep 10
kubectl -n app logs deploy/frontend --tail=2
```

```
connected to database.data
connected to database.data
```

(`set env` changes the Deployment's Pod template, so it replaces the Pod, as lesson 01b's patch did. The old Pod takes up to 30 seconds to stop, so if `logs` still shows the error, wait and ask again.) No restart, no extra replicas and no retries would have helped, because nothing below DNS was ever broken.

**Clean up:**

```bash
# [mac]
kubectl delete namespace app data
```

> **Check yourself —** the ticket's error said `lookup database … no such host`, which pointed straight at DNS. Another app, hitting the same fault, might only log `connection failed` or `i/o timeout`. Why does the method start at question 1 whatever the error message says?

<details>
<summary>Answer</summary>

Because the message is written by the application's own code, several layers above the fault. Many clients wrap every failure in one generic message, and a slow walk through the search list can use up a client's time limit, so it reports the timeout it hit instead of the `NXDOMAIN` it was handed. A message tells you that the app gave up and roughly when, not what failed. This one happened to be precise: agnhost is written in Go, and Go's resolver says `no such host`. Use the message as a hint, but start at question 1 anyway, and let the files tell you which layer it is.

</details>

> **You understand this when you can** take a ticket with only an error message, run the five questions in order on the real Pods, prove four layers healthy, and pin the fault to the one file that lied: here, `resolv.conf`'s search list meeting a short name from the wrong namespace. And fix it in the app's setting, not the network.

**New words:** none. This lesson puts the act's tools to work on one ticket.

**Where you are now** — You've seen the method solve one bug with the answer written alongside. Next, check the whole act from memory with [Test yourself](test-yourself.md). Then [Diagnose it](diagnose.md) breaks the cluster four more ways and gives you only the ticket.

---

← Prev: **[A shell on the node](08d-debug-node.md)** · ↑ **[Act V overview](README.md)** · Next: **[Test yourself](test-yourself.md)** →
