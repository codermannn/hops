# Plan — the platform capstone

*Nothing here is built, and nothing has been created on GitHub. Anything not yet
run is in §11, "verify first". Nothing is committed.*

> **Status: direction approved.** The capstone is a multi-repo GitOps platform in its
> own GitHub organisation, run on one laptop, tracked on a GitHub Projects kanban board. Terraform
> manages what lives on github.com; Argo CD manages what lives in the cluster. Each phase is built
> after the act that teaches what it needs (§9), and the reader leads, as with every act.
> **The order to do it in, card by card, is [`capstone-route.md`](capstone-route.md)**: stages that
> pair reading with short primers and one-sitting cards, starting beside Act V.

The standard the reader asked for: everything done to best practice, **image versions and
certificates enforced and made seamless**, and every choice explained by the pain it prevents in the
real world, so that a staff engineer can reason about it, not just run it.

---

## 1. The organisation

Org name: the reader's choice (step 0, §8). `<org>` below.

| Repo | Holds | Changed by |
|---|---|---|
| `.github` | org profile, shared CI workflows, issue and PR templates (including the access request) | platform team |
| `platform-infrastructure` | Terraform for the org itself; the kind config (with the audit policy mounted) and bootstrap script; the `make debug` wrapper | platform team |
| `platform-gitops` | Argo CD bootstrap, ApplicationSets, AppProjects, namespaces (including `platform-debug`), quotas, RoleBindings, prod and debug grants | platform team; teams by PR |
| `platform-services` | Helm values for shared services, every chart version pinned | platform team |
| `team-storefront` | manifests and CI for its services | storefront team |
| `team-checkout` | manifests and CI for its services | checkout team |
| `platform-docs` | decision records, diagrams, runbooks, incident write-ups, `BOOTSTRAP-LOG.md` | anyone |
| `developer-portal` | Backstage (phase 11, optional) | platform team |

**Teams.** One list, `platform-infrastructure/teams.yaml`, is the single source of truth.
Terraform turns it into GitHub teams; the Keycloak realm in `platform-gitops` uses the same names.

| Team | Owns (Online Boutique services) |
|---|---|
| platform | the cluster, shared services, `loadgenerator` |
| storefront | `frontend`, `productcatalog`, `recommendation`, `ad`, `currency` |
| checkout | `checkout`, `cart` (+ Redis), `payment`, `shipping`, `email` |

`team-storefront` forks one service's source (`frontend`) so a real image is built by CI; the other
services use the upstream images, pinned by digest.

**Environments.** `dev` and `prod` are namespaces (`checkout-dev`, `checkout-prod`) in one cluster,
because two clusters do not fit in memory. Real companies give prod its own cluster; the
ApplicationSet cluster generator makes a second cluster one more entry, so nothing here has to be
redesigned when that happens.

## 2. Decisions

| Decision | Choice | Instead of, and why |
|---|---|---|
| IaC | **Terraform** | Pulumi: the reader's employer uses Terraform |
| What Terraform manages | **github.com only**: teams, repos, rulesets, Actions settings | the cluster and Keycloak: GitHub's CI runners cannot reach a laptop, and the cluster pulls its own config (§4) |
| State | **HCP Terraform, free plan**: remote, locked, encrypted | local or in git: state holds secrets and must be locked against two applies |
| Deploys | **pull**: Argo CD reads git | CI pushing with a kubeconfig: CI would hold cluster-admin, and the laptop would have to be reachable |
| Registry | **GHCR** for what CI builds; a **local password-protected registry** (`registry:2`, ~20 MB) is the one the cluster pulls from | Harbor: too heavy; Docker Hub: rate limits; the cluster pulling from GHCR: it would need a classic token or public packages, both outside this laptop |
| Secrets | **1Password**, via External Secrets' 1Password provider; env vars in CI | Vault: not allowed in this environment |
| Certificates | **your own root CA** (key in 1Password) → an intermediate in the cluster → cert-manager | Let's Encrypt: it cannot reach a laptop; self-signed per service: nothing can trust it |
| Board | **GitHub Projects** | Jira (separate from the code, not visible); OpenProject (memory, and nobody sees it) |

## 3. Images and versions: enforced, and seamless

**The paved road — what a team does: merge to `main`. Nothing else.**

1. The shared workflow (in `.github`, called with a few lines from the team repo) tests, then builds
   the image **once**, for both `amd64` and `arm64`.
2. Tags: `sha-<commit>` always, and `vX.Y.Z` when a release tag is pushed. OCI labels record the
   commit and repo, so any running image leads back to its source.
3. Trivy scans it; the build fails on a fixable critical.
4. It is pushed to GHCR, **signed with cosign keyless** (the signature is bound to the workflow's
   identity through GitHub's OIDC token; there is no key to leak), with an SBOM attached as a signed
   attestation.
5. A developer runs `make release-frontend DIGEST=…`: it verifies the signature, mirrors the image, and opens the PR that sets the **digest** in the team's `dev` overlay. CI itself holds no write access and opens no PRs (decision 0005). Merging the PR lets Argo CD roll it out.
6. **Promotion to prod** is a button: a `promote` workflow copies the digest that is running in
   `dev` into the `prod` overlay as a PR, which needs the team's CODEOWNERS approval. Prod never
   rebuilds; it runs the exact bytes `dev` tested.
7. Renovate keeps everything else current: chart versions, upstream image digests, base images,
   and the pinned Actions, as grouped PRs with a dashboard issue.

**The guardrails — three layers, one policy set.**

| Layer | What runs | It catches |
|---|---|---|
| PR (shift left) | the same Kyverno policies, run with `kyverno apply` on the rendered manifests | a bad manifest before it merges |
| Admission | Kyverno in the cluster | anything that reached the API another way |
| Running | Trivy Operator reports; a dashboard of every running image and its age | a CVE published after the image shipped |

The admission policies, each rolled out in **Audit** first (read the PolicyReports, fix what they
find), then **Enforce**:

- images only from the local registry; upstream images and CI's GHCR builds are **mirrored** there by digest (signed, scanned) so the cluster pulls from nothing else
- every image by **digest**; no `:latest`, no bare tags
- every `ghcr.io/<org>/` image carries a cosign signature from **the shared workflow on `main`**:
  a laptop build, or a fork's, is refused
- ephemeral (debug) containers use only the approved `ghcr.io/<org>/debug-tools` digest (§4b); this
  one is admission-only, since no manifest contains it

**Registry hygiene.** A scheduled workflow deletes old untagged images, but never a digest that any
overlay in any repo still names, because that image is somebody's rollback.

**The pain this prevents — what a staff engineer has to reason about**

| Pain in the real world | Why it hurts | The answer here |
|---|---|---|
| A tag is a pointer, not a version | `v1.4` can be re-pushed; two nodes run different bytes under one name | deploy by digest; Kyverno refuses tags |
| "What is running in prod?" takes an afternoon | images have no link back to source | OCI labels + one dashboard query |
| Rollback fails: the image was cleaned up | retention ran on age alone | retention skips every referenced digest |
| Docker Hub rate limits, or a registry outage | Pods rescheduled during an outage hit `ImagePullBackOff` everywhere at once | GHCR, digests that stay cached on nodes, an optional pull-through cache (§11) |
| Works on the laptop, `exec format error` in CI, or the reverse | `arm64` laptop, `amd64` runners | multi-arch builds; check upstream images (§11) |
| The CVE treadmill | the base image needs a patch, the app code did not change | Renovate bumps base digests, and the rebuild is the normal pipeline |
| Signatures you cannot verify | the signing identity changed when a workflow file was renamed; Sigstore is unreachable | identity pinned to the shared workflow; a written decision on failing closed vs open |
| Central CI breaks every team at once | one edit to the shared workflow | shared workflows are versioned; teams pin `@v1` |
| Policy switched straight to Enforce | the first deploy after it fails for everyone | Audit → read reports → Enforce, per policy |

## 4. Certificates and trust: enforced, and seamless

**The paved road — what a team does: add a hostname to its HTTPRoute. Nothing else.**

The platform team owns one shared Gateway with a certificate for `*.apps.<domain>`, issued and
renewed by cert-manager. Teams attach routes to it and never see a key.

**The hierarchy.**

```text
root CA            10 years   created once with openssl (Act VIII); key in 1Password, never in the cluster
└── intermediate   1 year     key from 1Password (`op read` at bootstrap; External Secrets from phase 5); cert-manager's ClusterIssuer
    └── leaf       short      per hostname or wildcard; renewed automatically at two-thirds of its life
```

A cluster compromise costs the intermediate, not the root: revoke it, sign a new one, and nothing
trusted outside the cluster changes.

**Sharing trust — the hard half, and the half most teams get wrong.** Issuing is easy; making every
client trust the issuer is where outages come from.

| Who must trust the root | How it gets there |
|---|---|
| your Mac's browser and `curl` | added to the Keychain once (a logged manual step) |
| the API server, to accept Keycloak logins | mounted into the kind node from the cluster config (IX 07) |
| every workload | trust-manager writes one CA bundle into every namespace; the shared deployment base mounts it and sets `SSL_CERT_FILE` |
| Kafka clients (phase 10) | Strimzi's own cluster CA is added to the same bundle |

**The guardrails.**

- Kyverno: team namespaces may not create Issuers, and every Certificate must name the platform
  ClusterIssuer, so nobody ships a self-signed certificate that nothing trusts.
- Kyverno: Gateway listeners are HTTPS; port 80 only redirects.
- Alerts: cert-manager reports each certificate's expiry; an alert fires when one is not renewed with
  a third of its life left, **including the intermediate**.
- A blackbox probe checks the certificate that is actually **served**, which catches the case where
  the Secret was renewed and the app never reloaded it.

**The pain this prevents**

| Pain in the real world | A real case | The answer here |
|---|---|---|
| Something expires and nobody owned it | O2's network went down in December 2018 over an expired certificate in Ericsson's software; Microsoft Teams in February 2020 | automatic renewal, plus an alert on the intermediate as well as the leaves |
| Renewed, but not reloaded | the app read its certificate once at start-up | probe what is served; restart on change where the app cannot reload |
| Every language has its own trust store | Java keystores, Python's `certifi`, Node's bundled list, distroless images with none | one bundle, mounted, `SSL_CERT_FILE`; Java handled explicitly |
| Rotating a CA breaks the clients | the old root expired before every client trusted the new one (Let's Encrypt's old root, September 2021) | rotation with an overlap: trust old and new → issue from new → remove old (a drill in phase 8) |
| "Works in the browser, fails in `curl`" | the server sent no intermediate; browsers fetch it, `curl` does not | serve the full chain; Act VIII 05 shows why |
| Name mismatch | the certificate names `checkout`, the client asked for `checkout.checkout-prod.svc` | names come from the route, not by hand |
| A private key in git or chat | it is copied forever | keys only in 1Password or in-cluster Secrets; Kyverno blocks hand-made TLS Secrets in team namespaces |
| Lifetimes are shrinking | public certificates drop to 47 days by 2029 (CA/Browser Forum ballot SC-081) | short leaves from day one, so renewal is exercised weekly, not yearly |
| A laptop's clock after sleep | certificates "not yet valid" | the kind node's clock is checked in the runbook |

**Kafka (phase 10).** Strimzi gives encryption in transit and per-app identity (mTLS, with a
`KafkaUser` per app and ACLs per topic) out of the box. Encrypting message contents is not built
in; it needs a proxy and a key store, and the usual stores are Vault (not allowed) or a cloud KMS
(dropped). The shop's data is fake, so it is described, not built.

## 4b. Debug access: who may start `kubectl debug`

**The paved road — what a developer does: `make debug POD=<pod> NS=<ns>`. Nothing else.** The
wrapper (in `platform-infrastructure`) supplies the approved image and the profile, so nobody types
either. It lands in Stage F as cards F3b–F17c in [`capstone-route.md`](capstone-route.md); the lesson
that teaches the mechanism is Act X 03b ([`debug-and-mesh-plan.md`](debug-and-mesh-plan.md)).

**Why it needs a design.** Debugging is a write to the cluster, not a read, and `kubectl debug` has
three modes that need different permissions:

| Mode | What RBAC must allow | Default here |
|---|---|---|
| Ephemeral container (`kubectl debug <pod>`) | `get pods`, `patch pods/ephemeralcontainers`, and `create pods/attach` for `-i` | dev: the owning team; prod: a time-boxed grant |
| Copy (`--copy-to`) | `create pods` in the namespace | nobody |
| Node (`debug node/<n>`) | `get nodes` (cluster scope) and `create pods` | break-glass only |

An ephemeral container cannot be removed from a Pod; the Pod must be deleted or rolled afterwards.
`pods/exec` is not part of any tier; only break-glass includes it.

**Three tiers, so the common case is easy and the dangerous one is slow.**

| Tier | Who | Where | How long | Approval |
|---|---|---|---|---|
| 1 Standing | the owning team | its own `-dev` namespaces | permanent | none |
| 2 Just in time | a named person | `*-prod` | 4 hours | access-request PR (in the real design, **an approver who is not the requester**; not enforced in the single-account reference build) |
| 3 Break-glass | platform on-call | node debug, `platform-debug` only | 1 hour | two approvers in the real design (not enforced in the reference build); written up after |

`platform-debug` is the one namespace where the node-debug Pod may be created, so it is the only
place with a Pod Security level that allows host access, and the only place a Kyverno exception
exists. Node debugging is not refused "in other namespaces" by a special rule: the RoleBinding for
`create pods` simply exists nowhere else.

**The people the demo uses** (all Keycloak users, in the groups from `teams.yaml`):

| Person | Group | What they can do |
|---|---|---|
| Ana | storefront | debug `frontend` in `storefront-dev`; refused in `checkout-dev` (tier 1) |
| Ben | checkout | nothing standing in prod; asks by PR for 4 hours on `payment` in `checkout-prod` (tier 2) |
| the contractor | none | read-only in prod; debug only if the request ticks "debug" (tier 2) |
| Priya | platform | node debug through break-glass (tier 3) |

**Four layers; each one stops something the others do not.**

| Layer | Mechanism | It stops |
|---|---|---|
| Who | RBAC: one `debugger` Role (the three rules above), bound per namespace | a person with no grant |
| What image | Kyverno ClusterPolicy on kind `Pod`, Audit → Enforce; the approved image is `ghcr.io/<org>/debug-tools` by digest, built and signed by the shared pipeline (§3) | a shell from a random registry |
| How privileged | Pod Security `restricted`; the wrapper passes `--profile=restricted` | the default profile, which adds `SYS_PTRACE` |
| Afterwards | audit policy at level `Request` on `pods/ephemeralcontainers`, plus a Falco rule on the debug image | "who did that, and what did they run" |

This policy cannot run in the PR check (§3), because a debug container is never in a manifest. It is
admission-only, which is why the audit log and Falco matter.

**Verified in the lab** (kind `dbglab`, Kubernetes 1.37.0, Kyverno 3.8.1 / v1.18.1, Falco with
`modern_ebpf`; `netlab` 1.36.1 for checks 1, 2 and 4):

| # | Check | Result |
|---|---|---|
| 1 | Does `-i` need `pods/attach`? | Yes. `kubectl attach` says `cannot create resource "pods/attach"`; **`kubectl debug -i` hangs silently** instead of printing it. "Debug hangs" means a missing `pods/attach`. |
| 2 | Does Pod Security check ephemeral containers? | Yes. The default profile is refused (`allowPrivilegeEscalation != false`, `SYS_PTRACE`); `--profile=restricted` is admitted. |
| 3 | Does a Kyverno rule on `Pod` fire on the subresource? | Yes. One policy refused `alpine:3.20` and admitted the approved image, with our message. **No second policy is needed.** |
| 4 | Are copy and node modes refused without their rules? | Yes: `cannot create resource "pods"` and `cannot get resource "nodes" … at the cluster scope`. |
| 5 | What does the audit log hold? | At `Request`: the image, the Pod, the subresource and the code, for allowed (200) **and refused (400)** attempts. Under impersonation `user` is the admin and the real caller is in `impersonatedUser`; with real OIDC logins `user` is the person. |
| 6 | Does Falco see a shell in a debug container? | A **custom rule on the debug image fired**. The stock "Terminal shell in container" rule needs a terminal and could not be tested here (no pseudo-terminal in the sandbox). A non-terminal shell raised no default alert. |
| 7 | Does the image rule work on a **digest**? | Yes. `busybox@sha256:…` (the approved one) admitted; the same name by tag, another registry's image and a wrong digest are all refused. The wrapper must pass the full `registry/name@sha256:…` form. |
| 8 | Does break-glass hold? | Yes. A ServiceAccount with `get nodes` (cluster) plus `create/get/delete pods` and `create pods/attach` in `platform-debug` only ran `debug node/… --profile=sysadmin` there (host root at `/host`). In any other namespace RBAC refused it; **even a cluster admin was refused in a `restricted` namespace** by Pod Security. `delete pods` is needed: node-debugger Pods are never removed for you. |
| 9 | Is `pods/exec` refused, and what does expiry do? | `exec` is refused (`cannot create resource "pods/exec"`). Deleting the RoleBinding refuses new debug at once, but **a debug container already added stays in the Pod** until the Pod is deleted. |
| 10 | Is a node-debug Pod audited? | **Not by the first policy**: only my own `exec` appeared, not the creation. With a rule at `Request` for `create pods` in `platform-debug`, the log records the person (`impersonatedUser`), the image, `hostPID`, `privileged` and the node, even for a failed attempt (500). |
| 11 | Does the Falco rule see node debug? | Yes, the same rule fired for a shell in a node-debugger Pod. |
| 12 | What if Kyverno is down? | **Every Pod creation is refused**, break-glass included (`failed calling webhook "validate.kyverno.svc-fail"`), for the minute or two the admission controller took to return after the API server restarted. |

What the checks changed in the design: the Falco rule keys on the **debug image** (a debug container
looks like any other to Falco), written with its registry (`ghcr.io/<org>/debug-tools`, not the bare
name; the first attempt matched nothing for that reason). The audit rule needs `Request`, not
`Metadata`, to record the image, and it needs a **second rule for node debug**, which creates a Pod
and never touches the three subresources. Changing an audit policy needs an API server restart, so
in kind it is edited in the mounted file and the cluster rebuilt (`make up`).

**Open decision from check 12:** Kyverno's image rule fails closed, so a Kyverno outage blocks
break-glass exactly when an incident may need it. Choose one, in the decision record (F17c): keep it
closed and run Kyverno with several replicas; or exclude `platform-debug` from the webhook and rely
on RBAC, Pod Security and audit there. Not decided here.

Also carry into the runbook: after a grant expires, delete the Pod (check 9), and delete the
node-debugger Pod after break-glass (check 8).

**The pain this prevents** (patterns from vendor and practitioner write-ups, not an authoritative
standard; the confidence is medium)

| Pain in the real world | The answer here |
|---|---|
| Standing prod access nobody remembers granting | prod grants expire in hours, in git, with the expiry visible (F6b, F7b) |
| The requester approves their own access | the ruleset requires an approver other than the author (real design; not enforced in the single-account reference build) |
| A debug shell from an unscanned public image | one signed image by digest; Kyverno refuses the rest, and says how to fix it |
| "Who was in that Pod?" | audit at `Request` names person, Pod and image, refused attempts included |
| The node is the blast radius | node debug is tier 3, one namespace, two approvers, one hour |
| The on-call cannot tell why debug fails | a diagnose drill: the error text tells RBAC, an expired grant, the image policy and Pod Security apart (F17c) |

**Time-bound prod access, and a log of what was run (added by request).** Prod access is already
a grant that expires (tier 2: 4 hours, an access-request PR, an expiry job that removes it from git,
Argo CD prunes it). Three more pieces make it auditable:

| Layer | Tool | What it records | What it cannot see |
|---|---|---|---|
| API calls | Kubernetes audit log (built) | who, which verb, which object, when; every `exec` and `debug` request | what was typed inside a shell |
| Commands inside Pods | **Tetragon** (Cilium's eBPF tool, `process_exec` events) | each program started in a Pod, with its arguments, Pod and namespace | the person (it sees the Pod, not the login); shell built-ins; keystrokes |
| Joining them | an **access report** per grant | for each expired grant: the audit events for that user in its window, plus the exec events in the Pods they entered | none of its own |

The report is a file written by a scheduled job after each grant expires, opened as a PR in
`platform/docs/access-log/`, so git is the ledger. Logs also leave the node (Loki, in the observability
stage) so an on-call cannot edit their own trail. Short Keycloak token lifetimes (minutes) mean a
revoked person stops working soon after the grant is removed.

Tools checked for this ([Tetragon docs](https://tetragon.cilium.io/docs/use-cases/process-lifecycle/process-execution/)):
- **Tetragon**: chosen; we already run Cilium. It logs the shell and each command run through
  `kubectl exec`; the default tracing does not report scripts run by an interpreter or shell built-ins.
  Licence not confirmed in my search; check before adopting.
- **Teleport**: not used. Since version 16 (March 2024) its Community Edition is under a commercial
  licence (free only under 100 employees and $10M revenue); it is not open source
  ([announcement](https://github.com/gravitational/teleport/discussions/39158)).
- **hoop.dev** (an access proxy that records sessions; the licence and recording claims come from its
  own blog) and **K8s-Janus** (just-in-time Pod access with a command trail): small projects,
  worth a look later, not adopted.
- Full keystroke or TTY recording stays out of scope: the open-source options found are young or
  vendor-described.

**Not built:** full session (TTY) recording; described only.

## 4b2. Who and what can reach a service: people and machines

Two questions are often mixed up: *who may use the Kubernetes API on a Pod* (kubectl, debug, exec), and
*who may call the service itself* (the payment service answering a request). Each has a person's
route and a machine's route, and **each is demonstrated, with a refusal and a success**:

| # | Caller | Target | Identity | Mechanism | Demo (success, then refusal) |
|---|---|---|---|---|---|
| 1 | a person | the cluster API (kubectl, debug) | Keycloak login, group claim | RBAC per team (tiers in 4b) | Ana debugs `frontend`; refused in `checkout-dev` |
| 2 | a program in the cluster | the cluster API | ServiceAccount, short-lived token (`kubectl create token --duration=10m`) | a Role bound to that account | the access-report job lists Pods and events; the same token cannot delete a Deployment |
| 3 | a program outside the cluster (CI) | the registry and GitHub | GitHub's OIDC token, no stored secret | keyless signing; read-only repository key for Argo CD | a signature names the workflow; a laptop build is refused |
| 4 | one service | another service | the calling Pod's labels and namespace | network policy, then **L7 rules**: only `checkoutservice` may call `PaymentService/Charge` | `checkout` charges; `frontend` and an intruder Pod are refused |
| 5 | an outside program | a service behind the Gateway | Keycloak **client-credentials** token (machine to machine) | a token check in front of the route | a request with a machine token works; none or a wrong audience gets 401 |
| 6 | a person | a service behind the Gateway | Keycloak browser login | the same check, with a login redirect | the browser reaches the page after login; a curl without a token gets 401 |
| 7 | a person or program | the debug tools (4b) | as 1 and 2 | tiers, grants that expire, command log | covered in 4b |

How a person differs from a machine in this platform: a person's identity comes from Keycloak and
their access is **time-boxed and logged per command** (4b); a machine's is a ServiceAccount or a
short-lived token with the narrowest Role, with **no password and no long-lived secret**, and its
use is logged by the API audit log. Rows 5 and 6 need a small token-checking proxy; the choice (an
oauth2-proxy-style component, or an Envoy filter) is made in the access stage after a real test.

**Decision: Istio for service-to-service TLS and authorization, in the shop namespaces only.** Cilium
stays for the network (layer 3 and 4 default-deny, Hubble, the Gateway). Istio (sidecar mode, minimal
profile; 1.31.2, published 16 days before the choice, per decision 0002) adds what Cilium's Gateway
cannot: **mutual TLS between services** (`PeerAuthentication: STRICT`), **authorization by service
identity** (`AuthorizationPolicy` naming the caller's ServiceAccount, e.g. only `checkoutservice` may
call `paymentservice`), and **JWT validation** (`RequestAuthentication`) for row 5. All of these are
ordinary Kubernetes objects in git, applied by Argo CD, so authentication and authorization are
managed in GitOps like everything else; the Keycloak realm is code too. Browser login (row 6) still
needs a login proxy (oauth2-proxy with Keycloak), because Istio checks tokens but does not run the
login redirect.
Costs, stated up front: about 2 GiB more memory (control plane about 1 GiB, a sidecar per Pod); two
proxies per request; Cilium's own layer-7 policies must **not** be used on meshed Pods (they would see
encrypted traffic), so the layer-7 rule in row 4 becomes an Istio `AuthorizationPolicy`; Cilium needs
`socketLB.hostNamespaceOnly: true` to work with sidecars (from its documentation; verify in the test).
Verify first: Istio with Cilium's kube-proxy replacement on this cluster; the memory total with
observability on; that Argo CD syncs the mesh objects cleanly.

**Reaching UIs from outside the cluster.** The shop already answers on `http://localhost:8080`. Other
UIs (Argo CD, Grafana, Keycloak, Hubble) get a hostname each on the same Gateway
(`argocd.capstone.test`, ...), with one line in `/etc/hosts` (`127.0.0.1 argocd.capstone.test ...`),
then HTTPS once certificates exist. The ports are published on `127.0.0.1` only, deliberately: nothing
on your network can reach the cluster. Opening it to the LAN is possible (`listenAddress: 0.0.0.0`) and
not recommended.

**Services on demand for developers (self-service).** A developer asks by pull request, never by
ticket: (1) **a new service**: add a folder under `apps/<team>/<name>/`; an ApplicationSet generates
its Argo CD Application, and the team's namespace already exists; (2) **a database**: a
`Cluster` object (CloudNativePG, an operator for PostgreSQL, v1.30.1) in the team's folder, so a
team gets its own Postgres with a Secret holding the credentials; (3) **a preview environment per
pull request** (optional; needs a GitHub token in Argo CD and extra memory). Each request is reviewed
as a diff, and Kyverno/quotas limit what a team can ask for.

**Calling a service while developing it.** If a service is not exposed (and most should not be), a
developer still needs to send it requests. Four ways, from simplest:

| Way | How | Needs | Built here |
|---|---|---|---|
| `make call` | a short-lived `kubectl port-forward`, then one `grpcurl` run in a container, then the forward stops | the `pods/portforward` permission in a `dev-client` Role; the service's `.proto` (these services have **no reflection**) | yes (card K5), tested on `productcatalogservice`, `currencyservice` and `cartservice` |
| a dev box | a small Pod in the team namespace with `grpcurl`, `curl` and the protos; `make devbox` starts it, you work inside, it is deleted after | a network rule and, under Istio, a ServiceAccount allowed by the `AuthorizationPolicy`; it only exists in `*-dev` | card K6 |
| a route on the Gateway | for HTTP services meant to be reached: an `HTTPRoute` with a hostname | team owns the route | the shop's frontend, now; Argo CD and Hubble in F4f |
| run your code locally against the cluster | tools such as mirrord or Telepresence swap your laptop process in for the Pod | extra components in the cluster and a developer licence check | described, not built |

Port-forward is a fourth permission to hand out (after `patch pods/ephemeralcontainers`, `create
pods/attach`, `create pods/exec`): it is recorded by the audit log (`pods/portforward`, at Metadata),
it is only given in `*-dev` as standing access, and in prod it comes as a time-boxed grant like debug.
Observed: a `port-forward` still worked with default-deny in place, because it travels through the
kubelet, not the Pod network; so network policy does not control it, RBAC and audit do.

## 4c. Incidents you can replay, and guides for every developer task

**Incident library (observability and debugging).** Every incident is a folder in
`platform/docs/incidents/<name>/` with the same six parts, and **nothing is written until it has been
run for real**:

| Part | Content |
|---|---|
| Inject | `make incident NAME=<name>` breaks the dev shop the same way every time |
| Symptom | what the alert, dashboard or customer sees, with the real output |
| Diagnose | the commands, in order, each with its real output (the five questions: what, where, since when, what changed, who is affected) |
| Resolve | the commands that fix it, and how to confirm it is fixed |
| Reset | `make incident-reset` puts the shop back |
| Prevent | the guard that should have caught it (a policy, an alert, a test) |

First set: a tag that does not exist (`ImagePullBackOff`); a bad config (`CrashLoopBackOff`); a memory
limit too low (`OOMKilled`); a readiness probe that never passes (no endpoints); a Service selector
typo; a missing allow rule under default-deny; CoreDNS scaled to zero; Redis down (cart fails while the
rest works); a quota that blocks scale-up; a bad release the canary rolls back; an expired
intermediate certificate; Kyverno down (all Pod creation refused); a deleted image blocks a rollback;
Argo CD out of sync after a hand edit; an expired access grant ("on-call cannot debug prod"); a
latency fault from Chaos Mesh. Every alert carries a `runbook_url` to its folder.

**Developer guides.** At the end of the build, the use cases are listed from three sources: the gap
log, the demo script, and every Makefile target. Each becomes one page under `platform/docs/how-to/`
with the commands and real output, and a **cold-start test**: a fresh clone in a clean folder follows
the page, and every place it fails becomes a fix to the page. The first list (to be corrected by that
exercise): run the platform locally; change a service and see it in dev; promote to prod; roll back;
request prod access; debug a Pod; read logs, metrics and traces; add a service; add a hostname; add a
secret; add an alert or dashboard; upgrade a dependency; understand a policy denial; add or remove a
team member; rotate a certificate; respond to an incident.

## 4d. Nothing new in the capstone: every tool is taught first

**The rule.** A tool may appear in a capstone card only if a lesson, or a crash course (route T1 to
T15), has already introduced it for the reader. Before each stage starts, its tools are checked against
the table below; any "missing" one is taught first, or the card waits. The table was made on
2026-11-01 by counting how much of each lesson is about the tool (a lesson counts as *taught* when the
tool is its subject, about 15 mentions or more, not a passing word).

| Tool | Course today | To close before the capstone uses it |
|---|---|---|
| Loki, Falco, Kyverno, cosign, SBOMs, Prometheus, Grafana, cert-manager, Helm, kustomize, Cilium | **taught** | check depth at the pass plan; add the capstone use case as an example |
| Trivy, Keycloak, Hubble, Gateway API, kind | partly | Trivy: scan lesson 08 is thin, add a section; Keycloak: planned IX 07; Hubble: add dropped-traffic reading to the default-deny lesson; Gateway API: add host-network mode and the `ingress` identity (G-020, G-027) |
| Argo CD | mentioned | planned lesson VII 08d; add app of apps, `prune: false`, self-heal, hook Jobs (G-028 to G-033, G-039) |
| Argo Rollouts | mentioned | planned XI 05d |
| Istio | mentioned | planned X 09b to 09d; add `PeerAuthentication`, `AuthorizationPolicy`, `RequestAuthentication` in git (G-034) |
| OpenTofu / Terraform | absent from lessons | planned VII 08e |
| Tempo, OpenTelemetry, Alloy | mentioned | planned XI 06b; Alloy's kernel-log source is new (card G3b) |
| External Secrets | mentioned | Act X 11 introduces it; add the Kubernetes-provider setup used here |
| **Tetragon** | **absent** | **new lesson, Act XII: "who ran what in this Pod"** (process exec events, joined to the audit log; G-023) |
| **Chaos Mesh** | **absent** | add to the planned XI 07 "breaking it on purpose" |
| **trust-manager** | **absent** | add to the planned VIII 07 (the certificate that expired on a Saturday): one bundle in every namespace |
| Redis | mentioned | crash course T3 |
| gRPC, protobuf, `grpcurl` | mentioned | crash course T4 (G-035) |
| PostgreSQL, CloudNativePG | mentioned | crash course T12 |
| MkDocs and Zensical | absent | crash course T2 |
| GitHub Actions, Renovate | absent | primers G4 and D3 (already in the route) |
| `make`, Homebrew, `jq`, `yq` | absent | crash courses T1, T15 |

**How this is enforced.** Each stage's first card is "check the tools against §4d". The act pass plans
(approved by the reader before any lesson is edited) take the "to close" column as their input, which
keeps this plan and the course from drifting apart. No lesson is edited by this table; it is the
evidence for the pass plans.

## 5. Terraform

```text
platform-infrastructure/
├── modules/          github-team, github-repo — versioned with git tags
├── stacks/
│   └── github-org/   teams.yaml → teams and members; repos; rulesets; Actions settings
└── cluster/          kind config and the bootstrap script (not Terraform)
```

- **One directory per stack, each with its own state**, so a mistake in one cannot plan changes to
  another. Stacks pin module versions (`?ref=v1.2.0`), so a module change is promoted on purpose.
- **Not CLI workspaces for environments.** Workspaces share one backend and one set of credentials,
  which is exactly what separate environments must not share. If a second org or environment
  arrives, it is a second directory with its own state and credentials.
- **Versions pinned**: Terraform, providers, and the committed `.terraform.lock.hcl`.
- **State remote and locked** (HCP Terraform). Never in git: it holds secrets.
- **CI**: on a PR, `fmt -check`, `validate`, `tflint`, a Trivy config scan, and the `plan`
  posted as a comment. `apply` runs only after merge, from the plan that was reviewed, gated by a
  GitHub environment that needs approval.
- **Credentials**: a GitHub App (short-lived installation tokens, scoped to this org), its key in
  1Password. Never a personal token.
- **Drift**: a scheduled `plan` that fails if anything changed by hand. Terraform has no loop
  watching; this job is the loop. VII 08e teaches why.

What Terraform cannot do, and so goes in the bootstrap log (§8): create the org itself, and create
the Project board.

## 6. CI design

- **One shared pipeline.** Reusable workflows live in `.github` and are versioned; a team repo's
  workflow is a few lines that call `@v1`.
- **Least privilege.** Every job declares `permissions:`; the default is read-only.
- **No long-lived secrets.** GitHub's OIDC token signs images; the GitHub App token runs Terraform.
- **Actions pinned to a commit**, kept current by Renovate.
- **Required checks set by Terraform** through rulesets, not clicked into each repo.
- **CI never touches the cluster.** It builds, signs, and opens PRs; Argo CD pulls. No runner ever
  runs on the laptop: a self-hosted runner on a public repo would run a stranger's PR on your Mac.
- **Fast**: path filters, build caches, one job per concern, `concurrency` so a new push cancels the
  old run.

## 7. Deployment strategies

| Strategy | Where | Taught in |
|---|---|---|
| Rolling update | most services | VII 02 |
| Ordered install (sync waves) | the platform bootstrap | VII 08d |
| Canary that rolls itself back on the SLO (Argo Rollouts) | `frontend` | **XI 05d (new)** |
| Canary by traffic weight (mesh) | `checkout`, optional | X 09d |
| Blue-green | described, not built: it needs twice the resources | — |

## 8. Tracking: the board, kanban, and the log

**The board.** One org-level Project, which pulls in issues from every repo.

| Field | Values | Why |
|---|---|---|
| Status | Backlog → Ready → In progress → In review → Done | the board's columns |
| Phase | 1–11 | milestones belong to one repo; a field spans all of them |
| Size | S / M / L | to see what clogs the board |
| Started, Finished | dates | cycle time |

**Kanban, taught as the board is built**: primers K1–K8 in the route, each placed where its idea
first matters. The board, a change end to end (issue → branch → PR → merge → the card moves itself),
written column policies, slicing work to one sitting, handling scope that grows, measuring cycle
time, retros, and releases. GitHub's column limits are advisory (the count turns red, nothing
blocks), as Jira's are. Against the Scrum the reader uses in Jira at work: no sprints and no
estimates as a commitment; work flows, and the limit replaces the sprint boundary.

**The bootstrap log.** `platform-docs/BOOTSTRAP-LOG.md`: every `gh` command that changed GitHub,
in order, with the date, why, the exact command, and its real output (tokens removed). The rule:
anything repeatable goes into Terraform, so the log stays short. Claude asks before every command
that changes GitHub.

| Step | How | Why not Terraform |
|---|---|---|
| 0. Create the org | the reader, on github.com | GitHub has no API to create an org on github.com |
| 1. Give `gh` the scopes | `! gh auth refresh -s project,admin:org` | it is your login |
| 2. Create `platform-docs`, start the log | `gh repo create` | the log must exist before Terraform does; imported into Terraform afterwards |
| 3. Create the Project and its fields | `gh project create`, `gh project field-create` | the provider has no resource for the new Projects |
| 4. Board view, column limits | the website, logged as manual steps | not in the API |
| 5. The GitHub App for Terraform | the website | it is the credential Terraform uses |

## 9. The phases, in reading order

Each phase is a finished, demonstrable thing on its own. Phases 1, 2 and 6 alone are the showcase.

| Phase | After | What |
|---|---|---|
| 1 | VII | Modern base: three-node kind on Cilium, Hubble, Gateway API, default-deny, Online Boutique (HTTP) |
| 2 | VII | The org: Terraform for GitHub; Argo CD from `platform-gitops`; CI to GHCR by digest; promotion by PR |
| 3 | VIII | TLS and trust: root CA in 1Password, intermediate in the cluster, cert-manager, trust-manager, HTTPS everywhere |
| 4 | X | Tenancy and access: Keycloak logins mapped to team RBAC, a repo per team held in by AppProjects, prod on request, debug access in three tiers (§4b), audit dashboard |
| 5 | X | Hardening and supply chain: Pod Security restricted, the image and certificate policies of §3–4 (Audit → Enforce), the debug-image policy, Trivy Operator, Falco (including the debug-shell rule), the break-glass drill |
| 6 | XI | Observability: Prometheus, Grafana, Loki and Tempo, kernel logs (to Loki, with the OOM and similar events also as Prometheus metrics), dashboards of your own, an SLO, certificate-expiry and running-image panels |
| 7 | XI | Progressive delivery: Argo Rollouts canary on `frontend`, rolled back by the SLO |
| 8 | XI | Break it: Chaos Mesh incidents plus an expired intermediate, a CA rotation, a deleted image, a mutable tag; each written up |
| 9 | XII | eBPF depth: inspecting what Cilium's kube-proxy replacement (on since phase 1) did; Beyla adds metrics to services nobody instrumented |
| 10 | optional | Kafka through Strimzi: topics and users requested from team repos, mTLS, the CA in the shared bundle |
| 11 | optional | Backstage: a portal over the same repos and teams |

What each phase needs, and where it is taught, is in
[`reference/curriculum.md`](curriculum.md).

**Memory** (estimates; measured in phase 1, with Docker at 10 GB): Online Boutique ~1.3 GB of
requests, Cilium and Hubble ~0.5, Argo CD ~0.5–1, Keycloak ~0.5–1, the observability stack ~2–3,
the rest small. Phases 10 and 11 (Kafka ~1–1.5, Backstage ~1.5–2) need something else switched off.

## 10. What the course gains

| Planned lesson | Use case | Teaches |
|---|---|---|
| VII 08e Terraform: desired state with no controller | a branch rule was switched off for a hotfix and stayed off for a month | Terraform, state, plan, provider, module |
| VIII 07 The certificate that expired on a Saturday | the intermediate expired; the renewed certificates were fine, but one service trusted only the old bundle | intermediate CA, rotation, trust bundle |
| X 12b A repo per team | a team's repo shipped a ClusterRole, and Argo CD applied it | ApplicationSet, AppProject |
| XI 05d A deploy that rolls itself back | errors doubled for twenty minutes after a deploy before anyone looked | Argo Rollouts, analysis, automatic rollback |

Not lessons: CI pipelines, GHCR, Renovate and the board are not Kubernetes, and are built and
explained in the capstone itself.

**Ordering fix.** Phase 1 used to install cert-manager after Act VII, before Act VIII teaches what a
certificate is. HTTPS now has its own phase, after Act VIII.

## 11. Verify first

Each is checked when its phase starts, not before.

- Online Boutique v0.10.7's upstream images are **`amd64` only** (checked: all 11). Docker runs them under emulation on an `arm64` Mac; checked in WP2: a kind node's containerd pulls and runs an amd64-only manifest too (the .NET `cartservice`, 0 restarts). `frontend` is built by our own multi-arch pipeline; the other ten stay upstream, pinned by digest.
- HCP Terraform's free plan still covers this size of org.
- The reader's 1Password plan has service accounts (External Secrets and CI need one); if not,
  env vars only.
- GitHub's hosted `arm64` runners are free for public repos; if not, `buildx` with emulation.
- How many auto-add workflows the free GitHub plan gives a Project.
- `registry.terraform.io` and GHCR are reachable from this sandbox, or the reader runs those steps.
- keycloak-config-cli (realm as code, applied by Argo CD) works with the Keycloak version we pin.
- Whether a pull-through cache earns its memory, or the node's image cache is enough.
- Debug access (§4b), still unverified: the stock Falco rule "Terminal shell in container" on a real
  terminal (run it once in your own terminal and log it); the Kyverno-outage decision (§4b, check 12);
  an interactive session already open when its grant is revoked (needs a real terminal); the
  "approver is not the author" ruleset setting (skipped in the reference build: one account). Checks 1–12 in §4b are done.
