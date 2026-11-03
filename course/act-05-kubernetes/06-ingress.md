# Ingress — the front door

Everything so far lives inside the cluster. The CNI plugin wires Pods to each other, and a Service's NAT rules live in each node's own tables. A Pod address (`10.244.x`) and a ClusterIP (`10.96.x`) mean nothing to your laptop, or to a customer on the internet.

There are two ways in that need nothing new. You could give every site its own port on the nodes (a NodePort, in the optional [Service shapes](05b-service-shapes.md)), and customers would type `https://shop.example:31006`. Or you could give every site its own public address from a cloud, and pay for twenty addresses for twenty sites. What a real company wants is different: twenty websites and APIs, all on port 443, all HTTPS, all behind **one** public address.

Two of them, `api.example.test` and `app.example.test`, arrive at the same IP on the same port. Can the NAT rules from lesson 04 send them to different places? And if not, what can?

```mermaid
flowchart LR
  U["your Mac"] -- "https://api…  https://app…<br/>one address, port 443" --> IC["?"]
  IC -- "api.example.test" --> A["Pods of api"]
  IC -- "app.example.test" --> B["Pods of app"]
  classDef here stroke-width:3px;
  class IC here;
```

*This lesson: one entrance for many websites.*

![One gateway fronting many services behind it](../../illustrations/09-cloud-modern/api-gateways.svg)

### Two sites, one address

Make two backends. agnhost answers `/hostname` with its Pod name, so you'll always see which one you reached:

```bash
# [mac]
for a in api app; do
  kubectl create deployment $a --image=registry.k8s.io/e2e-test-images/agnhost:2.53 -- /agnhost netexec --http-port=8080
  kubectl expose deployment $a --port=80 --target-port=8080
done
kubectl rollout status deployment api
kubectl rollout status deployment app
```

Both are ordinary ClusterIP Services, unreachable from your Mac. The one address your Mac *can* reach is `127.0.0.1` on ports 80 and 443. Lesson 01's cluster config mapped those two ports into the control-plane node:

```bash
# [mac]
docker port netlab-control-plane
```

```
80/tcp -> 0.0.0.0:80
443/tcp -> 0.0.0.0:443
6443/tcp -> 127.0.0.1:49906
```

So both sites must come in at `127.0.0.1:443`, which reaches the control-plane node's port 443.

> **Predict first —** write, on paper, the two NAT rules (lesson 04's kind) on that node that would send `api.example.test` to the `api` Pod and `app.example.test` to the `app` Pod. What does each rule match on?

You don't need to run these. They're what you'd have to write:

```
iptables -t nat -A PREROUTING -p tcp --dport 443 -j DNAT --to-destination <api Pod>:8080   # for api…?
iptables -t nat -A PREROUTING -p tcp --dport 443 -j DNAT --to-destination <app Pod>:8080   # for app…?
```

The two rules match **exactly the same thing**: TCP, port 443. A NAT rule sees addresses and ports, and both requests have the same ones, so the first rule would win for both sites. There's no option to match a site's name, because the name isn't in the IP or TCP header at all. Act III showed where it travels:

- **SNI**: in the TLS hello, the first message, unencrypted. It's how a server knows which certificate to show before anything is encrypted.
- **`Host:`**: in the HTTP request, which travels *inside* the encryption.

Both are inside the TCP connection's data, which a NAT rule never reads. Something has to accept the connection, decrypt it, and read which site it's for. You need a program: a **reverse proxy**, a server that accepts the request and makes a new one to the right backend ([Act III 04](../act-03-the-internet/04-http.md) met the idea). In a cluster, the proxy runs as a Pod and is configured from Kubernetes objects instead.

![A middleman in front of the clients, then one in front of the servers](../../illustrations/06-core-services/reverse-proxy-vs-forward-proxy.svg)

### Install the proxy

There are two parts:

- an **Ingress**: an object you write, a routing table that says "this host and path go to this Service"
- an **Ingress controller**: the proxy program that watches Ingress objects and does what they say. Clusters don't come with one, so you install it.

This lesson uses **ingress-nginx**, nginx plus a program that rewrites nginx's config from Ingress objects. It's the controller most existing clusters use, but the project has now **retired**: its final release was v1.15.1 in March 2026, and its own README says "If you are not already using ingress-nginx, you should not be deploying it". You'll still meet it everywhere, and it shows the idea clearly, so install that last release, pinned by its tag. For new work, its successor is the **Gateway API** ([06b](06b-gateway-api.md)).

Installing the controller means creating its objects: a Namespace, the Deployment that runs nginx, a Service and more: 19 in all. The project publishes them as one **manifest**, a YAML file of objects separated by `---`.

`kubectl apply -f` sends every object in a file to the API server, as `-f -` did in lesson 01c. Given a web address, kubectl downloads the file first. The tag `controller-v1.15.1` pins which file. (`apply`, not `create`: a second run updates instead of failing.)

Made for kind, its Deployment asks for `hostPort` 80 and 443: "publish this container's ports 80 and 443 on its node's ports 80 and 443", which lesson 01 published to your Mac:

```bash
# [mac]
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.15.1/deploy/static/provider/kind/deploy.yaml
```

The proxy has to run on the node whose ports are published, the control plane. That node carries the label `ingress-ready=true` from lesson 01's config, but this manifest's `nodeSelector` (lesson 01b) doesn't ask for it, so the scheduler may put the proxy on the worker. Add it (copy as is):

```bash
# [mac]
kubectl -n ingress-nginx patch deployment ingress-nginx-controller \
  -p '{"spec":{"template":{"spec":{"nodeSelector":{"ingress-ready":"true","kubernetes.io/os":"linux"}}}}}'
kubectl -n ingress-nginx rollout status deployment ingress-nginx-controller --timeout=240s
kubectl -n ingress-nginx get pods -o wide
```

```
NAME                                       READY   STATUS    RESTARTS   AGE   IP           NODE
ingress-nginx-controller-5b9b5fd68-tbbn4   1/1     Running   0          51s   10.244.0.5   netlab-control-plane
```

(Why can it run on the control plane at all, with its taint? The manifest gives it a **toleration**, a line in the Pod's spec saying "I accept this taint", as CoreDNS and kube-proxy have.)

Note the proxy's IP: `10.244.0.5`, an ordinary Pod address, not the node's. So how does the node's port 443 reach it? Through the one CNI plugin lesson 03 said wasn't in use yet, `portmap`. For a Pod that asks for a `hostPort`, it writes a DNAT rule on that node:

```bash
# [mac]
docker exec netlab-control-plane sh -c "iptables-save -t nat | grep -- '--dport 443 -j DNAT'"
```

```
-A CNI-DN-c4fbabc5d69f5fb0f8be6 -p tcp -m tcp --dport 443 -j DNAT --to-destination 10.244.0.5:443
```

Node port 443, rewritten to the proxy Pod's port 443: a lesson 04 rule, written by a CNI plugin. So NAT and the CNI still carry every packet to the proxy, and the two sites arrive there together. What they can't do is read the name. That's the proxy's job.

> **Predict first —** no Ingress exists yet. You call `https://api.example.test/` at `127.0.0.1`. What answers?

`--resolve api.example.test:443:127.0.0.1` tells `curl` "use this address for this name", so you need no DNS and no `/etc/hosts` edit. `-k` skips checking the certificate, for now:

```bash
# [mac]
curl -sk --resolve api.example.test:443:127.0.0.1 https://api.example.test/hostname -o /dev/null -w '%{http_code}\n'
```

```
404
```

nginx answered, and has nowhere to send you. (If your shell has an `HTTPS_PROXY` set, add `--noproxy '*'` to these `curl`s.)

### A certificate, kept in a Secret

To serve HTTPS, the proxy needs a certificate and its private key (Act III). Make a **self-signed** one, a certificate that vouches for itself, covering both names. `req -x509` makes a certificate rather than a request to sign one, `-nodes` leaves the key without a password, `-newkey rsa:2048` makes a new key, and `-subj "/CN=…"` sets its main name. `-addext "subjectAltName=…"` lists the names it's valid for, which is the list clients actually check:

```bash
# [mac]
openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
  -keyout tls.key -out tls.crt \
  -subj "/CN=api.example.test" \
  -addext "subjectAltName=DNS:api.example.test,DNS:app.example.test"
```

Kubernetes keeps keys in a **Secret**, an object for small sensitive files. A TLS Secret holds exactly two, `tls.crt` and `tls.key`:

```bash
# [mac]
kubectl create secret tls example-tls --cert=tls.crt --key=tls.key
kubectl get secret example-tls
```

```
NAME          TYPE                DATA   AGE
example-tls   kubernetes.io/tls   2      0s
```

(Use `kubectl create secret tls` rather than writing the Secret's YAML by hand. It checks the files and gets the type and key names right.)

### The routing table

Now the Ingress: two hosts, each to its Service, and one `tls` block naming the Secret:

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: two-sites
spec:
  ingressClassName: nginx
  tls:
    - hosts: [api.example.test, app.example.test]
      secretName: example-tls
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service: { name: api, port: { number: 80 } }
    - host: app.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service: { name: app, port: { number: 80 } }
EOF
kubectl get ingress two-sites
```

```
NAME        CLASS   HOSTS                               ADDRESS     PORTS     AGE
two-sites   nginx   api.example.test,app.example.test   localhost   80, 443   10s
```

`ingressClassName: nginx` says which controller should act on it. A cluster can run several. `path: /` with `pathType: Prefix` means "every path". `ADDRESS` can take a few seconds to fill in. On a cloud it would be a public IP; on kind it's `localhost`, the port mapping.

> **Predict first —** three calls to the same address and port: `api…`, `app…`, and `nope.example.test`. What does each get?

```bash
# [mac]
for h in api app nope; do
  curl -sk --resolve $h.example.test:443:127.0.0.1 https://$h.example.test/hostname -o /tmp/out -w "$h: %{http_code} "
  head -1 /tmp/out
done
```

```
api: 200 api-86b79696fd-mghl9
app: 200 app-5769bbc85c-4f4t4
nope: 404 <html>
```

**Same IP, same port, different Pods.** Nothing about the network address chose the backend. The proxy read a name and chose. `nope` matches no rule, so nginx answers `404` itself.

### Which name, and when?

The proxy has to choose a certificate before anything is encrypted, so it can't use `Host:` for that. Ask for each name with `openssl s_client`. Its `-servername` option is the SNI it sends:

```bash
# [mac]
openssl s_client -connect 127.0.0.1:443 -servername api.example.test </dev/null 2>/dev/null | grep -E '^subject|Verify return'
openssl s_client -connect 127.0.0.1:443 -servername nope.example.test </dev/null 2>/dev/null | grep '^subject'
```

```
subject=CN=api.example.test
Verify return code: 18 (self-signed certificate)

subject=O=Acme Co, CN=Kubernetes Ingress Controller Fake Certificate
```

For `api…` you get your certificate. For a name no Ingress lists, the controller shows its own placeholder. So the proxy reads the name **twice**: from SNI, unencrypted, to pick the certificate, and then from `Host:`, decrypted, to pick the backend. That's also why the site you visit is visible to the network even over HTTPS.

Drop `-k` and `curl` checks the certificate, as Act III's chain of trust says it should:

```bash
# [mac]
curl -sS --resolve api.example.test:443:127.0.0.1 https://api.example.test/hostname
curl -sS --cacert tls.crt --resolve api.example.test:443:127.0.0.1 https://api.example.test/hostname; echo
```

```
curl: (60) SSL certificate OpenSSL verify result: self-signed certificate (18)

api-86b79696fd-mghl9
```

Refused, because nobody vouches for it. Tell `curl` to trust that one certificate (`--cacert`) and it's accepted, because its names include the one you asked for.

### Where TLS stops

The proxy decrypted the request to read `Host:`. What does it send onward? Make one request to `app`, then read the proxy's own access log, whose last line is that request:

```bash
# [mac]
curl -sk --resolve app.example.test:443:127.0.0.1 https://app.example.test/hostname -o /dev/null
kubectl -n ingress-nginx logs deploy/ingress-nginx-controller --tail=1
kubectl get pods -o wide -l 'app in (api,app)'
```

```
192.168.65.1 - - [22/Oct/2026:00:32:42 +0000] "GET /hostname HTTP/2.0" 200 20 "-" "curl/8.23.0" 40 0.002 [default-app-80] [] 10.244.1.82:8080 20 0.001 200 089e6dfeb7cee2a2f98af7458a6350eb

NAME                   READY   STATUS    RESTARTS   AGE   IP            NODE
api-86b79696fd-mghl9   1/1     Running   0          26m   10.244.1.81   netlab-worker
app-5769bbc85c-4f4t4   1/1     Running   0          26m   10.244.1.82   netlab-worker
```

Read the line in pieces: who called (`192.168.65.1`, Docker Desktop's side of the port mapping), the request, `[default-app-80]` (namespace, Service and port it matched), and then **`10.244.1.82:8080`**, where it sent the request. That's the `app` **Pod's** address, not the Service's ClusterIP. ingress-nginx reads the Service's EndpointSlice itself and connects straight to a Pod, so lesson 04's NAT rules aren't involved on this hop. The connection is plain HTTP to port 8080. The agnhost Pod has no certificate at all.

So the HTTPS handshake from Act III happens **at the controller and nowhere else**. Inside the cluster, the request travels unencrypted. Encryption all the way to the Pod is a separate thing to add, usually with a **service mesh**: a small proxy next to every Pod that encrypts Pod-to-Pod traffic (Act IV 03e built the trick it uses). Asked "is it HTTPS end to end?", most clusters answer no.

<!-- figure: k8s-ingress-path -->

```
  your Mac:  curl https://api.example.test   (--resolve → 127.0.0.1)
       │  one address, port 443: kind's port mapping (a cloud LoadBalancer elsewhere)
       ▼
  ingress-nginx Pod on netlab-control-plane (hostPort 443)
       │  SNI "api.example.test"  → picks the certificate from the Secret
       │  ── TLS ENDS HERE ──
       │  Host: api.example.test  → picks Service api → its EndpointSlice
       ▼  plain HTTP, straight to a Pod address (no ClusterIP on this hop)
  api Pod 10.244.1.81:8080  →  read()
```

### The proxy says no

The controller also checks every Ingress *before* it's stored, through an **admission webhook**: the API server calls the controller and asks "is this one acceptable?" Try a second Ingress that claims a host and path that `two-sites` already has:

```bash
# [mac]
kubectl apply -f - <<'EOF'
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: copycat
spec:
  ingressClassName: nginx
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service: { name: app, port: { number: 80 } }
EOF
```

```
Error from server (BadRequest): error when creating "STDIN": admission webhook "validate.nginx.ingress.kubernetes.io" denied the request: host "api.example.test" and path "/" is already defined in ingress default/two-sites
```

Refused, and never stored. Nothing was wrong with *who* asked; the webhook judged the object's **contents**. [Act X 04](../act-10-cluster-security/04-deciding-before-it-exists.md) comes back to this kind of check.

### The keys to every site

Because TLS ends at the controller, it holds the private key for every site it serves, and so does every Secret. How well protected is the one you made?

```bash
# [mac]
kubectl get secret example-tls -o jsonpath='{.data.tls\.key}' | base64 -d | head -1
```

```
-----BEGIN PRIVATE KEY-----
```

That's **base64**, an encoding, not encryption. Anyone allowed to read Secrets in this namespace can read the key. The controller is one of the most valuable targets in a cluster: whoever controls it holds every site's key and sees every request in plain text.

**When the `curl`s fail:** `Connection refused` on `127.0.0.1:443` means nothing holds the port. Either the controller isn't running on the control-plane node (`kubectl -n ingress-nginx get pods -o wide`), or your cluster was made without lesson 01's port mappings. A `503` means the host matched but the Service has no ready Pods. Look at its EndpointSlice (lesson 04).

**Clean up:**

```bash
# [mac]
kubectl delete ingress two-sites
kubectl delete secret example-tls
kubectl delete service api app
kubectl delete deployment api app
rm -f tls.crt tls.key
kubectl delete --ignore-not-found -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.15.1/deploy/static/provider/kind/deploy.yaml
```

(`--ignore-not-found` because the manifest's two setup Jobs delete themselves when they finish.)

> **Check yourself —** one controller serves both hostnames with one certificate file. Before it can pick a certificate, nothing is decrypted yet. How did it know you wanted `api.example.test`? And what does it read *after* decrypting, and why?

<details>
<summary>Answer</summary>

From **SNI**: the client puts the hostname in its first TLS message, unencrypted (Act III), and the proxy uses it to choose a certificate. After the handshake it decrypts the request and reads the `Host:` header to choose the backend, because routing rules match the host (and path) of the request itself. So a TLS-terminating front door reads the name twice. That's also why the site you visit is visible on the network even under HTTPS.

</details>

> **You understand this when you can** say why NAT rules can't send two HTTPS sites on one address to different Services, and what an Ingress controller does instead. Install one, route two hosts to two Services and get a `404` for a third, then show where the name is read twice (SNI for the certificate, `Host:` for the backend). Find in the access log that the controller connects to a Pod over plain HTTP, show the webhook refusing an Ingress, and show that a TLS Secret is only base64.

**New words:** Ingress · Ingress controller · reverse proxy · Secret · admission webhook

**Not in this act:** getting real certificates automatically (cert-manager with Let's Encrypt), and paths, rewrites and other annotations. Encryption between Pods is in [Act X 09](../act-10-cluster-security/09-encryption-between-pods.md).

**Go deeper (optional):** [Gateway API](06b-gateway-api.md), Ingress's successor, then [splitting traffic by weight](06c-traffic-split.md).

**Where you are now** — Traffic can now get in, by name, and reach any Pod. And so can any Pod reach any other Pod, in any namespace: that's lesson 03b's flat network. What if `app` should be able to call `api`, but nothing else should? There's no firewall anywhere in what you've built.

---

← Prev: **[CoreDNS — /etc/hosts for the cluster](05-coredns.md)** · ↑ **[Act V overview](README.md)** · Next: **[Network Policy](07-network-policy.md)** →
