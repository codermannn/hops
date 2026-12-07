# Reading it before it is encrypted

Act XI 06d made a map of where an encrypted call's plain text exists. Its last row was "inside the process, before encryption", needing "root on the node", and it was left for this act. Lessons 01 and 02 have now given you root on the node and probes that run inside the kernel.

Here is the situation. A vendor's agent runs in your cluster and reports home over HTTPS every two seconds. The security team wants to know exactly what it sends. It has no sidecar, it won't write a key log, and the vendor won't say. Lesson 06d's wire capture would show only the host name, the sizes and the timing.

> **Predict first —** commit to an answer for each.
> **(a)** The agent encrypts with OpenSSL's library. At what moment, in which function, does its plain text exist for the last time?
> **(b)** A probe there needs no key, and no change to the agent. What does it need instead?
> **(c)** Would the same probe work on `kube-apiserver`, which also speaks TLS?

### The map: a probe on a program's own function

The plain text exists in the agent's memory until the TLS library encrypts it. OpenSSL's function for that is `SSL_write`: the program hands it a buffer of plain text and a length, and it encrypts them and writes the result to the socket. A probe on the start of that function sees the buffer before encryption.

```
 agent's code ──► SSL_write(ssl, buffer, length) ──► encrypted bytes ──► socket ──► wire
                  ▲
                  a uprobe here reads `buffer`: the plain text
```

| Probe | Attaches to | Lesson |
|---|---|---|
| tracepoint, kprobe | a point in the kernel | 01 |
| **uprobe** | the start of a function in a program or library file | this one |

A **uprobe** is a kprobe for user space. The kernel puts a breakpoint in the file's code, so every process that runs that function from that file hits the probe.

### The bench

The same `netlab` cluster. `card-provider` is lesson 06d's HTTPS server. `agent.py` is the vendor's agent: every two seconds it sends a report, with an API key in a header, trusting only the provider's certificate. The agent runs on the last node, and a debug Pod on that node gets `bpftrace`, as in lesson 01.

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act12.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
mkdir -p before-tls && cd before-tls
cat >| provider.py <<'EOF'
import http.server, ssl, time

class Provider(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"            # keep the connection open; the client closes it
    def do_GET(self):
        if self.path.startswith("/charge"):
            time.sleep(3)                    # the provider is slow on this one path
        self.send_response(200); self.send_header("Content-Length", "9"); self.end_headers()
        self.wfile.write(b"approved\n")
    def log_message(self, *a): pass

server = http.server.HTTPServer(("0.0.0.0", 8443), Provider)
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain("/certs/tls.crt", "/certs/tls.key")
server.socket = ctx.wrap_socket(server.socket, server_side=True)
server.serve_forever()
EOF
cat >| agent.py <<'EOF'
import ssl, time, urllib.request

ctx = ssl.create_default_context(cafile="/certs/ca.crt")     # trusts only the provider's certificate
while True:                                                    # a vendor agent: reports home every 2 s
    req = urllib.request.Request("https://card-provider/report?customer=4471",
                                 headers={"X-Api-Key": "k-7f3a91"})
    urllib.request.urlopen(req, context=ctx, timeout=5).read()
    time.sleep(2)
EOF
NODE=$(kubectl get nodes -o jsonpath='{.items[-1:].metadata.name}')
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj "/CN=card-provider" \
  -addext "subjectAltName=DNS:card-provider" -keyout tls.key -out tls.crt 2>/dev/null
kubectl create secret tls card-provider --cert=tls.crt --key=tls.key
kubectl create configmap vendor --from-file=provider.py --from-file=agent.py
kubectl apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata: {name: card-provider, labels: {app: card-provider}}
spec:
  containers:
  - name: c
    image: python:3.12-slim
    command: ["python3", "/app/provider.py"]
    volumeMounts: [{name: app, mountPath: /app}, {name: certs, mountPath: /certs}]
  volumes:
  - {name: app, configMap: {name: vendor}}
  - {name: certs, secret: {secretName: card-provider}}
---
apiVersion: v1
kind: Service
metadata: {name: card-provider}
spec:
  selector: {app: card-provider}
  ports: [{port: 443, targetPort: 8443}]
---
apiVersion: v1
kind: Pod
metadata: {name: agent}
spec:
  nodeName: $NODE
  containers:
  - name: c
    image: python:3.12-slim
    command: ["python3", "/app/agent.py"]
    volumeMounts: [{name: app, mountPath: /app}, {name: certs, mountPath: /certs}]
  volumes:
  - {name: app, configMap: {name: vendor}}
  - {name: certs, secret: {secretName: card-provider, items: [{key: tls.crt, path: ca.crt}]}}
EOF
kubectl wait --for=condition=Ready pod/card-provider pod/agent --timeout=180s
kubectl debug node/$NODE --profile=sysadmin --image=nicolaka/netshoot -- sleep 3600 >/dev/null
sleep 5; DBG=$(kubectl get pods -o name | grep node-debugger | tail -1)
kubectl wait --for=condition=Ready $DBG --timeout=120s >/dev/null
kubectl exec $DBG -- sh -c 'apk add -q bpftrace && mount -t tracefs tracefs /sys/kernel/tracing'
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse.)

### Which library, which function

Find the agent on the node, and read which TLS library it has loaded. `/proc/<pid>/maps` lists every file mapped into a process's memory:

```bash
# [mac]
PID=$(kubectl exec $DBG -- pgrep -f /app/agent.py)
echo "the agent's PID on the node: $PID"
kubectl exec $DBG -- sh -c "grep -E 'libssl|libcrypto' /proc/$PID/maps | awk '{print \$6}' | sort -u"
```

```
the agent's PID on the node: 671294
/usr/lib/aarch64-linux-gnu/libcrypto.so.3
/usr/lib/aarch64-linux-gnu/libssl.so.3
```

OpenSSL's two libraries: `libssl` for the protocol and `libcrypto` for the ciphers. The path is the one *inside the agent's container*. From the node, `/proc/<pid>/root` is a view of that container's files, so the probe can name the exact file the agent uses. List the functions `bpftrace` can probe in it:

```bash
# [mac]
LIB=/proc/$PID/root/usr/lib/aarch64-linux-gnu/libssl.so.3
kubectl exec $DBG -- sh -c "bpftrace -l 'uprobe:$LIB:SSL_*' | wc -l; bpftrace -l 'uprobe:$LIB:SSL_write*'"
```

```
558
uprobe:/proc/671294/root/usr/lib/aarch64-linux-gnu/libssl.so.3:SSL_write
uprobe:/proc/671294/root/usr/lib/aarch64-linux-gnu/libssl.so.3:SSL_write_early_data
uprobe:/proc/671294/root/usr/lib/aarch64-linux-gnu/libssl.so.3:SSL_write_ex
uprobe:/proc/671294/root/usr/lib/aarch64-linux-gnu/libssl.so.3:SSL_write_ex2
```

558 functions, four of them writes. Python's `ssl` module calls `SSL_write_ex`, and older programs call `SSL_write`, so probe both. Both take the buffer as their second argument and the length as their third, so `arg1` and `arg2` (counting from zero), and `str(arg1, arg2)` reads that many bytes from the buffer:

```bash
# [mac]
kubectl exec $DBG -- timeout 5 bpftrace -e "uprobe:$LIB:SSL_write, uprobe:$LIB:SSL_write_ex { printf(\"%s: %s\n\", comm, str(arg1, arg2)); }" || true
```

```
Attached 2 probes
python3: GET /report?customer=4471 HTTP/1.1
Accept-Encoding: identity
Host: card-provider
User-Agent: Python-urllib/3.12
X-Api-Key: k-7f3a91
Connection: close

python3: HTTP/1.1 200 OK
Server: BaseHTTP/0.6 Python/3.12.16
Date: Sat, 28 Nov 2026 01:39:31 GMT
Content-Length: 9

python3: approved
python3: GET /report?customer=4471 HTTP/1.1
Accept-Encoding: identity
Host: card-provider
User-Agent: Python-urllib/3.12
X-Api-Key: k-7f3a91
Connection: close

python3: HTTP/1.1 200 OK
Server: BaseHTTP/0.6 Python/3.12.16
Date: Sat, 28 Nov 2026 01:39:33 GMT
Content-Length: 9

python3: approved
```

The whole request, in plain text, with no key and nothing changed in the agent: the customer number in the path, and the API key in a header. That answers (a) and (b): the last moment is the call to `SSL_write_ex`, and the probe needs only root on the node.

It also caught `HTTP/1.1 200 OK` and `approved`. Those are the *provider's* replies, written by a different process in a different Pod. The uprobe is on the library file, and the provider runs the same image, so it uses the same file. Every process on the node that encrypts with that file is now being read.

### Where it fails

Now (c). `kube-apiserver` also speaks TLS. Look for OpenSSL in it, from a debug Pod on the control-plane node:

```bash
# [mac]
API=$(kubectl -n kube-system get pods -o name | grep kube-apiserver | head -1)
CP=$(kubectl get nodes -o jsonpath='{.items[0].metadata.name}')
kubectl debug node/$CP --profile=sysadmin --image=nicolaka/netshoot -- sleep 3600 >/dev/null
sleep 5; CPDBG=$(kubectl get pods -o name | grep "node-debugger-$CP" | tail -1)
kubectl wait --for=condition=Ready $CPDBG --timeout=120s >/dev/null
kubectl exec $CPDBG -- sh -c 'P=$(pgrep -x kube-apiserver); echo "kube-apiserver, PID $P: $(grep -c libssl /proc/$P/maps) libssl mappings"; file -L /proc/$P/exe 2>/dev/null | cut -c1-140 || true'
```

```
kube-apiserver, PID 613: 0 libssl mappings
/proc/613/exe: ELF 64-bit LSB executable, ARM aarch64, version 1 (SYSV), statically linked, Go BuildID=8oMgUHWIrG-u4KqYvoeZ/FjGAfIl9NbxDTGk7
```

No `libssl` at all, and the program is `statically linked`, built with Go. Go has its own TLS code, compiled into each program, so there is no shared library function to probe. The same is true of Envoy, whose BoringSSL is compiled in. Tools such as Beyla and Pixie carry a separate probe for each runtime's own TLS functions, at addresses that change with every build. A uprobe reads plain text only where it knows which function to stop at.

### What it costs

This needed root on the node. Lesson 06 measures the least it needs, two capabilities that Pod Security's `baseline` refuses. First, notice what that access gives. Anyone who can run this on a node can read every OpenSSL connection on it, from every Pod, without a key and without a trace on the wire. Act X 09 found that Pod-to-Pod encryption protects the network, not the node. This is the same finding from inside the process. Under the General Data Protection Regulation (GDPR), the customer number and the API key above are exactly what such access exposes, so treat node-level tracing as access to every customer's data on that node.

### Tear it down

```bash
# [mac]
kubectl delete $DBG $CPDBG pod/agent pod/card-provider
kubectl delete service card-provider
kubectl delete configmap vendor
kubectl delete secret card-provider
kubectl get all
cd .. && rm -rf before-tls
```

Only `service/kubernetes` should be left.

> **Check yourself**
>
> 1. Why can a probe on `SSL_write_ex` read what the wire capture in lesson 06d couldn't?
> 2. How did you find which library and which file to probe?
> 3. Why did the probe also print the provider's replies?
> 4. Why doesn't the same probe work on `kube-apiserver`?
> 5. Who in your cluster could run this probe, and what could they read?

> **You understand this when you can** find the TLS library a process uses and read its plain text with a uprobe; say why one probe reads every process using the same file; and explain why statically linked programs need a different probe.

**New words:** uprobe · a probe on the TLS library

**Where you are now:** you can read an encrypted call from inside the process that makes it, and you know that the right to do so is the right to read every such call on the node.

**Which raises:** every probe so far has watched. An eBPF program can also *decide*, and a packet is the obvious thing to decide about. **Can a program drop a flood of packets before the kernel spends anything on them, and what would you no longer see if it did?**

---

↑ **[Act XII overview](README.md)** · Prev: **[What got loaded](02-what-got-loaded.md)** · Next: **[A packet dropped before iptables sees it](03-before-iptables-sees-it.md)** →
