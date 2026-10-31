# Plan — debugging a locked-down Pod, and the service mesh (Act X)

Four lessons in Act X, written when the reader reaches the act. Each is one idea, under about 3,000
words. The mesh lessons are optional and beyond the CKA/CKS syllabus. Every fact below was measured
once on `netlab` (kind, `kindest/node:v1.36.1`, arm64, Istio 1.31.1); re-run each when its lesson is
written, because Istio and the cluster move on.

Why they sit in Act X: debugging a hardened Pod needs RBAC (Act IX 06) and Pod Security and
capabilities (Act X 01, 03), and the mesh needs mTLS (Act VIII), workload identity (Act IX) and the
"mesh" row in Act X 09's comparison table.

## Placement

| # | File | One idea |
|---|---|---|
| B | `act-10-cluster-security/03b-debugging-a-locked-down-pod.md` | Debugging is a write to the cluster, and every guard you built refuses it |
| C | `act-10-cluster-security/09b-a-proxy-beside-every-pod.md` | A mesh is 03e's redirect, injected for you, with mTLS between proxies |
| D | `act-10-cluster-security/09c-when-the-sidecar-bites.md` | What a second program in every Pod costs and breaks |
| E | `act-10-cluster-security/09d-what-the-mesh-is-for.md` | A canary rollout of `payments` v2, retries, an injected fault, rollback from Git |

Istio, sidecar mode. Ambient mode is described in one table, not run.

## The lessons

**B · `03b-debugging-a-locked-down-pod` — every guard you built refuses the debugger.** *Wall:* on a
hardened namespace from Act X 03, lesson 08b's command fails. It shows, each with its real error:

- RBAC: a read-only ServiceAccount gets `cannot patch resource "pods/ephemeralcontainers"` ✔. One Role with `patch` on that subresource fixes it ✔. `pods/attach` is needed for `-i`: without it `kubectl attach` says `cannot create resource "pods/attach"`, and **`kubectl debug -i` hangs with no error** ✔.
- Copy and node modes need their own rules: `--copy-to` gives `cannot create resource "pods"`, `debug node/…` gives `cannot get resource "nodes" … at the cluster scope` ✔.
- An admission policy on kind `Pod` (Kyverno) also fires on `pods/ephemeralcontainers`, so a debug container can be limited to one approved image ✔.
- Pod Security `restricted` refuses the `general` and `netadmin` profiles, naming the rule each breaks ✔, and admits `--profile=restricted` ✔.
- Inside a `restricted` debug container, `tcpdump` fails: `Attempt to create packet socket failed - CAP_NET_RAW may be required` ✔.
- The `CapEff` comparison ✔ ties back to Act X 01: `general` adds `SYS_PTRACE`, `netadmin` adds `NET_ADMIN`. In an ordinary namespace `tcpdump` works even under `baseline`, because containerd gives `NET_RAW` by default.

The point to carry: debug access is a privilege like any other, and "who may attach a root shell to production Pods" is an RBAC question. The capstone builds the full design (tiers, wrapper, image policy, audit, Falco) in [`capstone-plan.md`](capstone-plan.md) §4b; this lesson teaches only the mechanism.

**C · `09b-a-proxy-beside-every-pod` (optional) — 03e for real.** *Wall:* Act X 09 ended with "a mesh gives
you an identity per workload" and never ran one. It points back at 03e rather than re-teaching
`REDIRECT`. The steps:

1. Install Istio (pinned, arm64) in sidecar mode and label one namespace for injection.
2. Watch a Pod come back with a second container.
3. Read the rules: with `ip netns exec` on the node, or `kubectl debug --target` from 08b, run `iptables-save -t nat` inside the Pod's namespace and find `ISTIO_OUTPUT`/`ISTIO_REDIRECT` and the `--uid-owner 1337 -j RETURN` that stops the proxy redirecting its own traffic. That's 03e's exemption list, written by an init container.
4. Where it meets Act V:
   - CoreDNS still resolves names.
   - The client app still dials the ClusterIP, but the proxy picks a Pod itself, so kube-proxy's DNAT may never fire (verify, §5).
   - NetworkPolicy now sees proxy-to-proxy traffic.
   - A sidecar shares the Pod's IP, so a policy can't tell the app from its proxy. Show what *can* differ per container: mounts, env, `securityContext`.
5. mTLS: permissive vs strict `PeerAuthentication`. A plaintext client from an unmeshed namespace works, then is refused. How to see which mode you're in.

**D · `09c-when-the-sidecar-bites` (optional) — the costs.**

- Startup order: the app starts before the proxy is ready, and its first calls fail.
- A Job that never finishes because the proxy keeps running.
- Native sidecars: an init container with `restartPolicy: Always`, which fixes both. It ties to Act VII 07's "why `Always` is rejected on a Job".
- Protocol detection: a port named `tcp` vs `http` (or `appProtocol`) decides whether retries and per-request metrics exist at all.
- The bill, measured: memory per sidecar (`crictl stats`) and added latency (100 requests with and without).
- The alternatives, briefly and honestly: ambient mode (a per-node proxy, `ztunnel`, plus optional waypoints), and eBPF (Cilium, Act X 09).
- It ends by using 08b to inspect a meshed Pod: the proxy container, its listeners, and its rules.

**E · `09d-what-the-mesh-is-for`.** The use case the mesh answers: roll `payments` v2 out to a
fraction of traffic, add retries, inject a fault to see them work, and roll back from Git.

## Measured facts to re-check

| Fact | Evidence |
|---|---|
| `kubectl debug` profiles | `general` (default), `baseline`, `restricted`, `netadmin`, `sysadmin`; `--keep-labels` and the `--keep-*-probe` flags default to false |
| RBAC | `cannot patch resource "pods/ephemeralcontainers"`; a Role with `patch` on that subresource fixes it |
| `pods/attach` | `kubectl debug -i` hangs silently without it; `kubectl attach` shows the Forbidden error |
| Copy and node modes | `--copy-to` needs `create pods`; `debug node/…` needs `get nodes` at cluster scope |
| Pod Security `restricted` | `general` and `netadmin` are refused (`violates PodSecurity "restricted:latest"`); `--profile=restricted` runs |
| `/proc/1/root` from a debug shell | works under `general`, `Permission denied` under `baseline` (no `SYS_PTRACE`); `kill 1` kills the app |
| Istio install | `istioctl x precheck` clean; `install --set profile=minimal` runs `istiod`; control plane about 1 GiB |
| Native sidecars | on by default: `istio-proxy` is an init container with `restartPolicy: Always`; a Job completes |
| Who writes the rules | an `istio-init` container, root, `NET_ADMIN` and `NET_RAW`; `ISTIO_INBOUND` redirects to 15006 |
| Envoy and kube-proxy | the proxy dials the Pod IP directly: node conntrack shows no ClusterIP rewrite |
| NetworkPolicy and sidecars | the policy must name the app's port (8080), not 15006 |
| mTLS modes | no `PeerAuthentication` by default, yet permissive (an unmeshed client gets 200); `STRICT` refuses it |
| Protocol detection | an unnamed port auto-detects; `tcp-web` turns off per-request metrics |
| Cost | each `istio-proxy` about 36–39 MB; 100 calls averaged 2.57 ms meshed against 2.00 ms plain |

## Updates that go with them

- Act X README (03b; 09b to 09d marked optional, beyond CKA), `lesson-index.md`, `data/curriculum.json`.
- `exam-prep/cks-domain-map.md`: the Istio row moves from partial to covered; `the-exam-path.md` lists 09b to 09d in the optional track.
- Act X 09's mesh row links to 09b; Act VII 07's "why `Always` is rejected on a Job" links to 09c.
- Regenerators, the harness, a lab run of every command, and the site build.

Kill only by PID and clean up every object.
