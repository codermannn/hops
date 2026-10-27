# The debugging method — five questions in order

This is the file the whole course was written to make possible. [The whole stack](../the-whole-stack.md) follows one packet that *succeeds*, layer by layer. This lesson is what you do when one of those layers lies.

You've built every piece by hand in this act: the Pod, its cable, the routes, the Service rules, the name, the firewall. When a call between Pods fails, the fault is in one of them. The mistake almost everyone makes is to guess: restart the Pod, add replicas, add retries, and stare at application logs for a problem four layers below the application.

Instead, ask five questions, in the order a call actually happens: the name, the route, the rules, the connection, the program. Each has a place that answers it and a tool that reads it.

> **Predict first —** before you look at the list: why that order? What goes wrong if you start with `tcpdump`?

A call goes through those steps in that order, so a fault in an earlier one makes every later one look broken. If the name doesn't resolve, no packet is ever sent, and `tcpdump` shows nothing, which looks like a network fault. Check each step only once the step before it is known to be good.

<!-- figure: debug-five-questions -->

```
  Question 1  Does the name resolve?      →  resolv.conf, dig +search              (lesson 05)
  Question 2  Is there a route?           →  ip route get                          (lessons 03, 03b)
  Question 3  Rewritten, or dropped?      →  iptables-save nat + filter,
                                             EndpointSlice, NetworkPolicy          (lessons 04, 07)
  Question 4  Does TCP connect?           →  tcpdump: SYN / SYN-ACK / RST          (Acts I–II)
  Question 5  Listening, and where?       →  ss -tlnp                              (Act I)
            ─────────────  read top to bottom, stop at the first lie  ─────────────
```

> **On your own machine —** the same five questions work when it is not a cluster at all. Start from the one failure you are most likely to hit that is not the cluster's fault: `kubectl` unable to reach it at all.

### Start state

A working path to practise on: a `db` Service in a namespace `shop`, and a `probe` Pod (netshoot) to ask the questions from.

```bash
# [mac]
kubectl create namespace shop
kubectl -n shop create deployment db --image=registry.k8s.io/e2e-test-images/agnhost:2.53 -- /agnhost netexec --http-port=8080
kubectl -n shop expose deployment db --port=80 --target-port=8080
kubectl -n shop run probe --image=nicolaka/netshoot -- sleep infinity
kubectl -n shop rollout status deployment db
kubectl -n shop wait --for=condition=Ready pod/probe
kubectl -n shop get pods,services -o wide
```

```
NAME                     READY   STATUS    RESTARTS   AGE   IP            NODE
pod/db-77c98c764-gmpkl   1/1     Running   0          2s    10.244.1.97   netlab-worker
pod/probe                1/1     Running   0          2s    10.244.1.98   netlab-worker

NAME         TYPE        CLUSTER-IP     EXTERNAL-IP   PORT(S)   AGE   SELECTOR
service/db   ClusterIP   10.96.173.83   <none>        80/TCP    2s    app=db
```

Open a shell in the probe for questions 1, 2 and 4:

```bash
# [mac] — second terminal
kubectl -n shop exec -it probe -- bash
```

Each question below shows the healthy answer, then what each kind of broken looks like.

---

### Question 1 — Does the name resolve?

The first thing a call by name does is look the name up. The file is the Pod's `/etc/resolv.conf` (lesson 05), and the test is a `dig` that uses its search list.

> **Predict first —** the probe is in `shop`. Which full name will `db` expand to, and what address should come back?

```bash
# [pod: probe]
cat /etc/resolv.conf
dig +search +noall +answer db
```

```
search shop.svc.cluster.local svc.cluster.local cluster.local
nameserver 10.96.0.10
options ndots:5

db.shop.svc.cluster.local. 30	IN	A	10.96.173.83
```

**Healthy:** one answer, and it's the Service's ClusterIP from `kubectl get services`.

**Broken, kind A, `NXDOMAIN`:** the name doesn't exist. The Service is misspelled, or it's in another namespace and you used the short name (lesson 05):

```bash
# [pod: probe]
dig +search +noall +comments nodb | grep status
```

```
;; ->>HEADER<<- opcode: QUERY, status: NXDOMAIN, id: 14697
```

**Broken, kind B, no answer at all:** `;; connection timed out; no servers could be reached`. The resolver couldn't ask anyone. Either CoreDNS is down (`kubectl -n kube-system get pods -l k8s-app=kube-dns`), something blocks the path to it (an egress policy, in the optional lesson 07b), or the Pod's `resolv.conf` doesn't name `10.96.0.10` at all (lesson 05's `dnsPolicy: Default`).

`NXDOMAIN` means "I asked, and the answer is *no such name*": a naming problem. No answer means "I couldn't ask": a DNS-server or path problem. Don't mix them up.

---

### Question 2 — Is there a route?

DNS gave you an address. Can the packet get out towards it?

> **Predict first —** the ClusterIP `10.96.173.83` is on no interface anywhere (lesson 04). What will `ip route get` inside the Pod say about it?

```bash
# [pod: probe]
ip route get 10.96.173.83
```

```
10.96.173.83 via 10.244.1.1 dev eth0 src 10.244.1.98 uid 0
```

**Healthy:** a route out of `eth0`, to `10.244.1.1`, the node end of the cable (lesson 03). The Pod's default route takes it like any other address. Inside the Pod, the packet is still addressed to the ClusterIP. It's rewritten on the **node**, in `PREROUTING`, when it arrives up the veth (lesson 04). Then the node routes it to the real Pod:

```bash
# [mac]
docker exec netlab-worker ip route get 10.244.1.97      # the db Pod's address
```

```
10.244.1.97 dev veth8e44997f src 10.244.1.1 uid 0
```

Down `db`'s own cable. For a Pod on the other node, you'd see the cross-node route from lesson 03b, `via 172.19.0.3`.

**Broken:** the route falls through to the wrong place. In lesson 03b, with the cross-node route deleted, `ip route get` said `via 172.19.0.1`, Docker's gateway, and the call timed out. Inside a Pod you might instead see `RTNETLINK answers: Network is unreachable`: the Pod has no default route, so the CNI plugin didn't finish wiring it (lesson 03). A routing fault is a CNI fault, not a Service or app fault.

---

### Question 3 — Is it rewritten, or dropped?

The packet leaves. Now: does a rule rewrite the ClusterIP to a Pod, and does anything drop it? These are the node's tables.

> **Predict first —** `db` has one ready Pod. What should the node's `nat` table hold for `shop/db`? And what would it hold if the Service had no Pods?

```bash
# [mac]
docker exec netlab-worker sh -c "iptables-save -t nat | grep 'shop/db' | grep -E 'KUBE-SERVICES|DNAT'"
kubectl -n shop get endpointslice
kubectl get networkpolicy -A
```

```
-A KUBE-SEP-WO3YPUE67OH7QSHR -p tcp -m comment --comment "shop/db" -m tcp -j DNAT --to-destination 10.244.1.97:8080
-A KUBE-SERVICES -d 10.96.173.83/32 -p tcp -m comment --comment "shop/db cluster IP" -m tcp --dport 80 -j KUBE-SVC-YXV5H5BMJ7R44KSX

NAME       ADDRESSTYPE   PORTS   ENDPOINTS     AGE
db-xxxxx   IPv4          8080    10.244.1.97   1m

No resources found
```

**Healthy:** a `KUBE-SERVICES` line for the ClusterIP and a `DNAT` to a Pod, an EndpointSlice with a ready address, and no policy in the way. Make one call, and conntrack holds the finished connection (lesson 04):

```bash
# [mac]
kubectl -n shop exec probe -- curl -s -o /dev/null http://db/hostname
docker exec netlab-worker conntrack -L -d 10.96.173.83
```

```
tcp  6 119 TIME_WAIT src=10.244.1.98 dst=10.96.173.83 sport=42116 dport=80 src=10.244.1.97 dst=10.244.1.98 sport=8080 dport=42116 [ASSURED] …
```

**Broken, kind A, no Pods behind the Service:** the `nat` lines are gone, and kube-proxy has put a `REJECT` in the **filter** table's own `KUBE-SERVICES` chain (lesson 04): `"shop/db has no endpoints" … -j REJECT`. The call fails **instantly**, with curl exit 7, "Could not connect to server". Then the EndpointSlice says why: no Pod matches the selector, or the Pods aren't ready (both are diagnose drills).

**Broken, kind B, a NetworkPolicy drops it:** the rules all look healthy, `kubectl get networkpolicy -A` lists a policy, and the call **times out** (exit 28). On this cluster, conntrack shows **no entry at all** for the blocked call: kindnet drops the first packet before conntrack has recorded the connection. Question 4 shows the difference on the wire.

---

### Question 4 — Does TCP connect?

DNS, route and rules are clean, so watch the packets. The file is the wire, read with `tcpdump` (Act II). You're looking for the handshake: SYN out, SYN-ACK back.

> **Predict first —** you capture inside the probe while it calls `http://db/`. Which address will the packets carry: the ClusterIP, or `db`'s Pod address?

```bash
# [pod: probe]
tcpdump -ni eth0 -c 3 'tcp port 80' &
curl -s -o /dev/null http://db/hostname
```

```
IP 10.244.1.98.59166 > 10.96.173.83.80: Flags [S], seq 4075719750, …
IP 10.96.173.83.80 > 10.244.1.98.59166: Flags [S.], seq 3524592142, ack 4075719751, …
IP 10.244.1.98.59166 > 10.96.173.83.80: Flags [.], ack 1, …
```

**Healthy:** SYN, SYN-ACK, ACK. And it's all **ClusterIP**, in both directions. The rewrite happens on the node, and conntrack undoes it on the reply, so from inside the Pod the reply really does seem to come from `10.96.173.83`. To see the Pod address, capture on the node instead (lesson 03b's `kubectl debug node/…`).

**Broken, kind A, silence:** SYN, and nothing back. Cause it with lesson 07's default-deny, a policy that selects `db` and allows nothing in:

```bash
# [mac]
kubectl -n shop apply -f - <<'EOF'
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: { name: db-closed }
spec:
  podSelector: { matchLabels: { app: db } }
  policyTypes: [ Ingress ]
EOF
```

Run the same capture and `curl` in the probe (add `-m 4` to the curl so it gives up), and the client tries again and again:

```
IP 10.244.1.98.44480 > 10.96.173.83.80: Flags [S], seq 3849222544, …
IP 10.244.1.98.44480 > 10.96.173.83.80: Flags [S], seq 3849222544, …
IP 10.244.1.98.44480 > 10.96.173.83.80: Flags [S], seq 3849222544, …
curl: (28) Connection timed out after 4002 milliseconds
```

The same SYN three times, a second apart, and no reply. Something dropped it silently: a `DROP`, a policy, or a route into nowhere. Go back to questions 2 and 3. Then remove the policy, so the next experiment isn't blocked too:

```bash
# [mac]
kubectl -n shop delete networkpolicy db-closed
```

**Broken, kind B, a reset:** SYN, then `[R.]`, a **RST**, straight back. Call `db`'s Pod on a port nothing listens on:

```bash
# [pod: probe]
tcpdump -ni eth0 -c 2 'tcp port 8081' &
curl -sS -m 3 http://10.244.1.97:8081/
```

```
curl: (7) Failed to connect to 10.244.1.97:8081 after 0 ms: Could not connect to server
IP 10.244.1.98.54962 > 10.244.1.97.8081: Flags [S], seq 1736144907, …
IP 10.244.1.97.8081 > 10.244.1.98.54962: Flags [R.], seq 0, ack 1736144908, win 0, length 0
```

The packet arrived somewhere alive, and that kernel said "nothing is listening on that port". Act I's SYN scan read the same answer. Go down to question 5.

So the tcpdump tells you which way to go. **Silence: the packet was killed before anything could answer**, so go back to questions 2 and 3. **A RST: it arrived somewhere alive that refused the port**, so go on to question 5. (One more instant failure exists: lesson 04's `REJECT` sends back an ICMP "port unreachable" instead of a RST, and curl reports it the same way, exit 7 after 0 ms.)

If the handshake **completes** and then nothing happens, the network is fine. You're looking at the application: a slow query, a deadlock, a wait on something else.

> **Check yourself —** two Pods can't reach a Service. In case A, `curl` fails instantly with exit 7; in case B, it hangs and exits 28. Where do you look first for each, and why is the fast failure the *easier* bug?

<details>
<summary>Answer</summary>

Case A: something *answered*, either a RST (nothing listening, question 5) or the `REJECT` for a Service with no Pods (question 3, read the EndpointSlice). Case B: nothing answered, so something dropped the packet: a NetworkPolicy, a `DROP`, or a missing route (questions 2 and 3). The fast failure is easier because a live kernel on the path made a decision and told you about it, which narrows the search to a few places. Silence only says the packet stopped, and finding *where* is the rest of the work.

</details>

---

### Question 5 — Is the app listening, and where?

Everything below the app checks out: the name resolved, the route exists, the rule rewrote, the SYN arrived. Is the program listening, and on which address? The file is the destination Pod's socket table, read with `ss` (Act I). The agnhost image has no `ss`, so borrow the node's, inside `db`'s namespace, as in lesson 02:

```bash
# [mac] — or in a node shell, without the docker exec
P=$(docker exec netlab-worker crictl pods --namespace shop --name db -q | head -1)
NS=$(docker exec netlab-worker crictl inspectp $P | grep -m1 /netns/ | sed 's#.*/netns/##; s#".*##')
docker exec netlab-worker ip netns exec $NS ss -tlnp
```

```
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      4096               *:8080            *:*    users:(("agnhost",pid=70271,fd=7))
```

**Healthy:** `*:8080` means every address in the Pod, `eth0` included. (It's the same as `0.0.0.0`, but for IPv6 too.)

**Broken, kind A:** no line for the port at all. The program crashed, or listens on a different port than the Service's `targetPort`.

**Broken, kind B, the classic:** listening only on `127.0.0.1`. Build one, a netshoot Pod whose `socat` binds to loopback:

```bash
# [mac]
kubectl -n shop run lo --image=nicolaka/netshoot -- socat TCP-LISTEN:9000,bind=127.0.0.1,fork,reuseaddr SYSTEM:'echo hi'
kubectl -n shop wait --for=condition=Ready pod/lo
LO=$(kubectl -n shop get pod lo -o jsonpath='{.status.podIP}')
kubectl -n shop exec lo -- ss -tlnp
kubectl -n shop exec lo -- sh -c 'echo | socat - TCP:127.0.0.1:9000'    # from inside its own Pod
kubectl -n shop exec probe -- curl -sS -m 3 http://$LO:9000/            # from another Pod
```

```
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      5          127.0.0.1:9000      0.0.0.0:*    users:(("socat",pid=1,fd=5))

hi

curl: (7) Failed to connect to 10.244.1.99:9000 after 0 ms: Could not connect to server
```

It answers from inside its own Pod, and refuses everyone else. That's the trap that survives perfect DNS, routes, rules and firewall: the program listens on the one address no other Pod can reach (Act I's loopback). From outside, it looks like question 4's RST, a closed port. Only `ss` shows that something *is* listening, on the wrong address. The fix is in the app's config (listen on `0.0.0.0`), not in the network.

**Clean up:**

```bash
# [mac]
kubectl delete namespace shop
```

Type `exit` in the probe shell.

### See the method solve a real bug

The five questions above are the reference. [The worked failure](09-debugging-walkthrough.md) runs them end to end on a broken app that you deploy, from a ticket with nothing but an error message. Try to solve it yourself first.

Then stop reading answers. [Diagnose it](diagnose.md) breaks a real cluster four different ways and hands you nothing but the ticket, including two failures with the identical symptom and different causes.

> **You understand this when you can** run the five questions in order on any Pod-to-Service call and name the file each one reads: `resolv.conf` and `dig` (1), `ip route get` (2), `iptables-save` with the EndpointSlice and NetworkPolicies (3), `tcpdump` (4), and `ss` (5). Tell `NXDOMAIN` from no answer, an instant refusal from a timeout, and silence from a RST, and say which way each one sends you. Read top to bottom, and stop at the first one that lies.

**New words:** none. This lesson only puts the act's tools in order.

**Where you are now** — You have a method. Question 5 borrowed the node's `ss` to look inside a bare Pod, and the walkthrough will borrow a whole shell beside one. Before that: what exactly is that borrowed shell, and what can't it see?

---

← Prev: **[Network Policy](07-network-policy.md)** · ↑ **[Act V overview](README.md)** · Next: **[A shell beside the app](08b-kubectl-debug.md)** →
