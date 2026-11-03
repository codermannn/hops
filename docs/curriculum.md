# What is taught where

The course's knowledge graph: each concept, the lesson that introduces it, and what the planned lessons and the capstone need. The harness checks that nothing is needed before it is introduced.

**Coverage:** 191 concepts (130 in built lessons, 61 planned), 20 planned lessons, 11 capstone phases. Coverage is partial by design: every concept in Act V's New words, plus everything a planned lesson or capstone phase depends on.

## Planned lessons, in reading order

### Act VII · 08d — Argo CD — the reconciler someone else wrote

*Use case:* Someone fixed prod with kubectl edit on Friday night; on Monday nobody knows what is running or why, and thirty Applications have no order between them.

**Teaches:** Application, app of apps, sync wave, prune

**Needs:**

- GitOps — [Act VII · 08b GitOps, which you have already built](../course/act-07-workloads/08b-gitops.md)
- Helm — [Act VII · 08 Shipping a set of objects](../course/act-07-workloads/08-shipping-a-set-of-objects.md)
- Kustomize — [Act VII · 08 Shipping a set of objects](../course/act-07-workloads/08-shipping-a-set-of-objects.md)
- CRD — [Act V · 06b Gateway API — who owns the front door](../course/act-05-kubernetes/06b-gateway-api.md)
- reconciliation — [Act V · 06b Gateway API — who owns the front door](../course/act-05-kubernetes/06b-gateway-api.md)

**Unlocks:** capstone phase 2

### Act VII · 08e — Terraform — desired state with no controller

*Use case:* Someone switched off a branch rule in GitHub's settings to push a hotfix, and it stayed off for a month, because nothing was watching.

**Teaches:** Terraform, Terraform state, plan, provider, module

**Needs:**

- reconciliation — [Act V · 06b Gateway API — who owns the front door](../course/act-05-kubernetes/06b-gateway-api.md)
- GitOps — [Act VII · 08b GitOps, which you have already built](../course/act-07-workloads/08b-gitops.md)
- Application — Act VII · 08d Argo CD — the reconciler someone else wrote *(planned)*

**Unlocks:** capstone phase 2

### Act VIII · 07 — The certificate that expired on a Saturday

*Use case:* The intermediate CA expired on a Saturday: the renewed certificates were fine, but one service still trusted only the old bundle, and checkout failed for six hours.

**Teaches:** intermediate CA, certificate rotation, trust bundle

**Needs:**

- certificate — [Act VIII · 05 A claim someone else vouched for](../course/act-08-trust/05-certificates.md)
- TLS — [Act III · 05 TLS](../course/act-03-the-internet/05-tls.md)
- mTLS — [Act VIII · 06 The lock, opened](../course/act-08-trust/06-tls-opened.md)
- cert-manager — [Act VII · 08c When the chart is not yours](../course/act-07-workloads/08c-when-the-chart-is-not-yours.md)

**Unlocks:** capstone phase 3

### Act IX · 07 — Logging in to the cluster

*Use case:* An engineer leaves the company, and everyone shared one admin certificate.

**Teaches:** structured authentication, identity provider, kubelogin, groups claim

**Needs:**

- OIDC — [Act IX · 05 Delegation without handing over a password](../course/act-09-identity/05-oauth2-and-oidc.md)
- JWT — [Act IX · 03 Taking the credential apart](../course/act-09-identity/03-jwt.md)
- token verification — [Act IX · 04 Trusting a token you did not issue](../course/act-09-identity/04-verifying-a-token.md)
- RBAC — [Act IX · 06 Two ways to write down a permission](../course/act-09-identity/06-rbac-and-abac.md)
- kubeconfig — [Act V · 01a Talking to the cluster — kubectl](../course/act-05-kubernetes/01a-talking-to-the-cluster.md)

**Unlocks:** capstone phase 4

### Act X · 03b — Debugging a locked-down Pod

*Use case:* On-call must debug a payments Pod in a restricted namespace, and kubectl debug is refused.

**Teaches:** auth can-i --subresource, debug permissions

**Needs:**

- ephemeral container — [Act V · 08b A shell beside the app — ephemeral containers](../course/act-05-kubernetes/08b-kubectl-debug.md)
- subresource — [Act V · 08b A shell beside the app — ephemeral containers](../course/act-05-kubernetes/08b-kubectl-debug.md)
- profile — [Act V · 08b A shell beside the app — ephemeral containers](../course/act-05-kubernetes/08b-kubectl-debug.md)
- RBAC — [Act IX · 06 Two ways to write down a permission](../course/act-09-identity/06-rbac-and-abac.md)
- Pod Security Admission — [Act X · 03 A default that refuses](../course/act-10-cluster-security/03-a-default-that-refuses.md)
- capability — [Act IV · 05c Who am I](../course/act-04-one-pretends-many/05c-who-am-i.md)

### Act X · 09b — A proxy beside every Pod

*Use case:* Security asks for every call between services to be encrypted and attributable, without changing a line of application code.

**Teaches:** service mesh, workload identity, PeerAuthentication, mesh request counters

**Needs:**

- transparent proxy — [Act IV · 03e The transparent proxy](../course/act-04-one-pretends-many/03e-the-transparent-proxy.md)
- sidecar — [Act IV · 03e The transparent proxy](../course/act-04-one-pretends-many/03e-the-transparent-proxy.md)
- mTLS — [Act VIII · 06 The lock, opened](../course/act-08-trust/06-tls-opened.md)
- NetworkPolicy — [Act V · 07 Network Policy — a filter table someone else has to enforce](../course/act-05-kubernetes/07-network-policy.md)
- Service — [Act V · 04 Services and kube-proxy — what answers to a ClusterIP?](../course/act-05-kubernetes/04-services.md)
- ephemeral container — [Act V · 08b A shell beside the app — ephemeral containers](../course/act-05-kubernetes/08b-kubectl-debug.md)

### Act X · 09c — When the sidecar bites

*Use case:* After the mesh went in, the nightly batch Job never finishes and checkout got slower.

**Teaches:** native sidecar, protocol detection, ambient mode

**Needs:**

- service mesh — Act X · 09b A proxy beside every Pod *(planned)*
- probes — [Act VII · 03 Who decides a container is working](../course/act-07-workloads/03-probes.md)

### Act X · 09d — What the mesh is for

*Use case:* payments v2 must reach 10% of customers first, and roll back in seconds if errors rise.

**Teaches:** traffic split, retry and timeout, fault injection

**Needs:**

- canary — [Act V · 06c Splitting traffic by weight](../course/act-05-kubernetes/06c-traffic-split.md)
- service mesh — Act X · 09b A proxy beside every Pod *(planned)*
- mesh request counters — Act X · 09b A proxy beside every Pod *(planned)*
- HTTPRoute — [Act V · 06b Gateway API — who owns the front door](../course/act-05-kubernetes/06b-gateway-api.md)
- GitOps — [Act VII · 08b GitOps, which you have already built](../course/act-07-workloads/08b-gitops.md)

### Act X · 12 — Many teams, one cluster

*Use case:* A contractor needs prod for two hours to debug a payment failure, then must lose it.

**Teaches:** tenancy, per-namespace grant, expiring access, generate rule

**Needs:**

- RBAC — [Act IX · 06 Two ways to write down a permission](../course/act-09-identity/06-rbac-and-abac.md)
- ResourceQuota — [Act X · 04 Deciding before it exists](../course/act-10-cluster-security/04-deciding-before-it-exists.md)
- Kyverno — [Act X · 05 Policy as a product](../course/act-10-cluster-security/05-policy-as-a-product.md)
- audit log — [Act X · 10 Seeing it happen](../course/act-10-cluster-security/10-seeing-it-happen.md)
- /host and chroot — [Act V · 08d A shell on the node — debug profiles](../course/act-05-kubernetes/08d-debug-node.md)
- GitOps — [Act VII · 08b GitOps, which you have already built](../course/act-07-workloads/08b-gitops.md)
- groups claim — Act IX · 07 Logging in to the cluster *(planned)*

**Unlocks:** capstone phase 4

### Act X · 12b — A repo per team

*Use case:* The checkout team's repo shipped a ClusterRole, and Argo CD applied it, because Argo CD can do anything in the cluster.

**Teaches:** ApplicationSet, AppProject

**Needs:**

- Application — Act VII · 08d Argo CD — the reconciler someone else wrote *(planned)*
- app of apps — Act VII · 08d Argo CD — the reconciler someone else wrote *(planned)*
- tenancy — Act X · 12 Many teams, one cluster *(planned)*
- RBAC — [Act IX · 06 Two ways to write down a permission](../course/act-09-identity/06-rbac-and-abac.md)
- GitOps — [Act VII · 08b GitOps, which you have already built](../course/act-07-workloads/08b-gitops.md)

**Unlocks:** capstone phase 4

### Act XI · 05c — A dashboard someone can read at 3 a.m.

*Use case:* Paged at 3 a.m.: the dashboard has forty panels and does not say whether the shop is down.

**Teaches:** RED, USE, dashboard variable, dashboard as code, SLO

**Needs:**

- panel — [Act XI · 05b A panel is a query](../course/act-11-observability/05b-a-panel-is-a-query.md)
- error budget — [Act XI · 05 An alert is a loop](../course/act-11-observability/05-an-alert-is-a-loop.md)
- GitOps — [Act VII · 08b GitOps, which you have already built](../course/act-07-workloads/08b-gitops.md)

**Unlocks:** capstone phase 6

### Act XI · 05d — A deploy that rolls itself back

*Use case:* After a Friday deploy, checkout errors doubled for twenty minutes before anyone looked, and the rollback was one command nobody ran.

**Teaches:** progressive delivery, analysis run, automated rollback

**Needs:**

- canary — [Act V · 06c Splitting traffic by weight](../course/act-05-kubernetes/06c-traffic-split.md)
- SLO — Act XI · 05c A dashboard someone can read at 3 a.m. *(planned)*
- alert — [Act XI · 05 An alert is a loop](../course/act-11-observability/05-an-alert-is-a-loop.md)
- Deployment — [Act V · 01 A cluster on your laptop — kind](../course/act-05-kubernetes/01-lab-with-kind.md)
- GitOps — [Act VII · 08b GitOps, which you have already built](../course/act-07-workloads/08b-gitops.md)

**Unlocks:** capstone phase 7

### Act XI · 06b — One request across three signals

*Use case:* The metric says checkout is slow, the log says nothing, and the trace is somewhere else.

**Teaches:** OpenTelemetry Collector, trace store, exemplar, ServiceMonitor

**Needs:**

- trace — [Act XI · 06 Which request was slow](../course/act-11-observability/06-which-request-was-slow.md)
- scrape loop — [Act XI · 04 The loop that scrapes](../course/act-11-observability/04-the-loop-that-scrapes.md)
- log shipping — [Act XI · 02 Copying it off the node](../course/act-11-observability/02-copying-it-off-the-node.md)
- CRD — [Act V · 06b Gateway API — who owns the front door](../course/act-05-kubernetes/06b-gateway-api.md)
- operator — [Act VII · 09 Adding a kind](../course/act-07-workloads/09-adding-a-kind.md)

**Unlocks:** capstone phase 6

### Act XI · 07 — Breaking it on purpose

*Use case:* During last month's outage, the alert that should have fired never did.

**Teaches:** chaos experiment

**Needs:**

- the five debugging questions — [Act V · 08 The debugging method — five questions in order](../course/act-05-kubernetes/08-debugging.md)
- alert — [Act XI · 05 An alert is a loop](../course/act-11-observability/05-an-alert-is-a-loop.md)
- RED — Act XI · 05c A dashboard someone can read at 3 a.m. *(planned)*
- DNS — [Act II · 04 DNS — the distributed naming database](../course/act-02-two-machines/04-dns.md)
- NetworkPolicy — [Act V · 07 Network Policy — a filter table someone else has to enforce](../course/act-05-kubernetes/07-network-policy.md)

**Unlocks:** capstone phase 8

### Act XII · 01 — Watching without stopping

*Use case:* Someone ran strace on a prod process to find a slow call, and made checkout far slower.

**Teaches:** bpftrace, kprobe and tracepoint

**Needs:**

- strace — [Act I · 03 Building minihttp, the listening server](../course/act-01-one-machine/03-minihttp-server.md)
- eBPF — [Act V · 04b Where kube-proxy runs out of road — rules, coin flips and what replaces them](../course/act-05-kubernetes/04b-kube-proxy-limits.md)

### Act XII · 02 — What got loaded

*Use case:* A node runs Cilium, Falco and a tracer, and nobody can say what each has put inside the kernel.

**Teaches:** BPF program, BPF map, verifier, bpftool

**Needs:**

- bpftrace — Act XII · 01 Watching without stopping *(planned)*
- runtime detection — [Act X · 10 Seeing it happen](../course/act-10-cluster-security/10-seeing-it-happen.md)
- Cilium — [Act V · 04b Where kube-proxy runs out of road — rules, coin flips and what replaces them](../course/act-05-kubernetes/04b-kube-proxy-limits.md)

### Act XII · 03 — A packet dropped before iptables sees it

*Use case:* A flood of junk traffic costs CPU even though an iptables rule drops every packet.

**Teaches:** XDP, tc hook

**Needs:**

- netfilter hooks — [Act IV · 03 iptables — the five hooks](../course/act-04-one-pretends-many/03-iptables-and-nat.md)
- stateful firewall — [Act IV · 03c The stateful firewall](../course/act-04-one-pretends-many/03c-the-stateful-firewall.md)
- BPF map — Act XII · 02 What got loaded *(planned)*

### Act XII · 04 — Cilium's datapath, opened

*Use case:* At thousands of Services the kube-proxy rule walk shows up in latency, and the platform team must decide whether to replace it.

**Teaches:** kube-proxy replacement, security identity

**Needs:**

- kube-proxy — [Act V · 04 Services and kube-proxy — what answers to a ClusterIP?](../course/act-05-kubernetes/04-services.md)
- Cilium — [Act V · 04b Where kube-proxy runs out of road — rules, coin flips and what replaces them](../course/act-05-kubernetes/04b-kube-proxy-limits.md)
- Hubble — [Act V · 04b Where kube-proxy runs out of road — rules, coin flips and what replaces them](../course/act-05-kubernetes/04b-kube-proxy-limits.md)
- NetworkPolicy — [Act V · 07 Network Policy — a filter table someone else has to enforce](../course/act-05-kubernetes/07-network-policy.md)
- BPF map — Act XII · 02 What got loaded *(planned)*
- XDP — Act XII · 03 A packet dropped before iptables sees it *(planned)*

**Unlocks:** capstone phase 9

### Act XII · 05 — Watching an app without touching it

*Use case:* The catalogue team will not add instrumentation this quarter, and the platform still needs their request rate, errors and latency.

**Teaches:** eBPF auto-instrumentation, uprobe

**Needs:**

- BPF program — Act XII · 02 What got loaded *(planned)*
- RED — Act XI · 05c A dashboard someone can read at 3 a.m. *(planned)*
- trace — [Act XI · 06 Which request was slow](../course/act-11-observability/06-which-request-was-slow.md)

**Unlocks:** capstone phase 9

### Act XII · 06 — The limits

*Use case:* The same eBPF tool works on one laptop and fails on another.

**Teaches:** BTF, CAP_BPF

**Needs:**

- BPF program — Act XII · 02 What got loaded *(planned)*
- verifier — Act XII · 02 What got loaded *(planned)*
- capability — [Act IV · 05c Who am I](../course/act-04-one-pretends-many/05c-who-am-i.md)

## The capstone

### Phase 1 — after Act VII

Modern base: three-node kind on Cilium, Hubble, Gateway API, default-deny policies, Online Boutique over HTTP

**Needs:**

- kind — [Act V · 01 A cluster on your laptop — kind](../course/act-05-kubernetes/01-lab-with-kind.md)
- Cilium — [Act V · 04b Where kube-proxy runs out of road — rules, coin flips and what replaces them](../course/act-05-kubernetes/04b-kube-proxy-limits.md)
- Hubble — [Act V · 04b Where kube-proxy runs out of road — rules, coin flips and what replaces them](../course/act-05-kubernetes/04b-kube-proxy-limits.md)
- Gateway API — [Act V · 06b Gateway API — who owns the front door](../course/act-05-kubernetes/06b-gateway-api.md)
- NetworkPolicy — [Act V · 07 Network Policy — a filter table someone else has to enforce](../course/act-05-kubernetes/07-network-policy.md)
- default-deny — [Act IV · 03c The stateful firewall](../course/act-04-one-pretends-many/03c-the-stateful-firewall.md)

### Phase 2 — after Act VII

The org: Terraform manages GitHub, Argo CD installs from platform-gitops, CI ships images to GHCR by digest, promotion by PR

**Needs:**

- Application — Act VII · 08d Argo CD — the reconciler someone else wrote *(planned)*
- app of apps — Act VII · 08d Argo CD — the reconciler someone else wrote *(planned)*
- sync wave — Act VII · 08d Argo CD — the reconciler someone else wrote *(planned)*
- prune — Act VII · 08d Argo CD — the reconciler someone else wrote *(planned)*
- Helm — [Act VII · 08 Shipping a set of objects](../course/act-07-workloads/08-shipping-a-set-of-objects.md)
- Kustomize — [Act VII · 08 Shipping a set of objects](../course/act-07-workloads/08-shipping-a-set-of-objects.md)
- Terraform — Act VII · 08e Terraform — desired state with no controller *(planned)*
- Terraform state — Act VII · 08e Terraform — desired state with no controller *(planned)*
- plan — Act VII · 08e Terraform — desired state with no controller *(planned)*
- module — Act VII · 08e Terraform — desired state with no controller *(planned)*

### Phase 3 — after Act VIII

TLS and trust: a root CA kept in 1Password, an intermediate in the cluster, cert-manager and trust-manager, HTTPS everywhere

**Needs:**

- certificate — [Act VIII · 05 A claim someone else vouched for](../course/act-08-trust/05-certificates.md)
- TLS — [Act III · 05 TLS](../course/act-03-the-internet/05-tls.md)
- cert-manager — [Act VII · 08c When the chart is not yours](../course/act-07-workloads/08c-when-the-chart-is-not-yours.md)
- intermediate CA — Act VIII · 07 The certificate that expired on a Saturday *(planned)*
- certificate rotation — Act VIII · 07 The certificate that expired on a Saturday *(planned)*
- trust bundle — Act VIII · 07 The certificate that expired on a Saturday *(planned)*

### Phase 4 — after Act X

Tenancy and access: Keycloak logins mapped to team RBAC, a repo per team held in by AppProjects, prod on request, audit dashboard

**Needs:**

- identity provider — Act IX · 07 Logging in to the cluster *(planned)*
- kubelogin — Act IX · 07 Logging in to the cluster *(planned)*
- groups claim — Act IX · 07 Logging in to the cluster *(planned)*
- RBAC — [Act IX · 06 Two ways to write down a permission](../course/act-09-identity/06-rbac-and-abac.md)
- tenancy — Act X · 12 Many teams, one cluster *(planned)*
- expiring access — Act X · 12 Many teams, one cluster *(planned)*
- audit log — [Act X · 10 Seeing it happen](../course/act-10-cluster-security/10-seeing-it-happen.md)
- ApplicationSet — Act X · 12b A repo per team *(planned)*
- AppProject — Act X · 12b A repo per team *(planned)*

### Phase 5 — after Act X

Hardening and supply chain: Pod Security restricted, image and certificate policies from Audit to Enforce, Trivy Operator, Falco

**Needs:**

- Pod Security Admission — [Act X · 03 A default that refuses](../course/act-10-cluster-security/03-a-default-that-refuses.md)
- Kyverno — [Act X · 05 Policy as a product](../course/act-10-cluster-security/05-policy-as-a-product.md)
- image scanning — [Act X · 08 What you shipped](../course/act-10-cluster-security/08-what-you-shipped.md)
- image signing — [Act X · 08b Who says so](../course/act-10-cluster-security/08b-who-says-so.md)
- runtime detection — [Act X · 10 Seeing it happen](../course/act-10-cluster-security/10-seeing-it-happen.md)
- trust bundle — Act VIII · 07 The certificate that expired on a Saturday *(planned)*

### Phase 6 — after Act XI

Observability: Prometheus, Grafana, Loki and Tempo, dashboards of your own, an SLO, certificate-expiry and running-image panels

**Needs:**

- scrape loop — [Act XI · 04 The loop that scrapes](../course/act-11-observability/04-the-loop-that-scrapes.md)
- alert — [Act XI · 05 An alert is a loop](../course/act-11-observability/05-an-alert-is-a-loop.md)
- SLO — Act XI · 05c A dashboard someone can read at 3 a.m. *(planned)*
- RED — Act XI · 05c A dashboard someone can read at 3 a.m. *(planned)*
- USE — Act XI · 05c A dashboard someone can read at 3 a.m. *(planned)*
- dashboard as code — Act XI · 05c A dashboard someone can read at 3 a.m. *(planned)*
- log shipping — [Act XI · 02 Copying it off the node](../course/act-11-observability/02-copying-it-off-the-node.md)
- trace store — Act XI · 06b One request across three signals *(planned)*

### Phase 7 — after Act XI

Progressive delivery: an Argo Rollouts canary on frontend, rolled back by the SLO

**Needs:**

- progressive delivery — Act XI · 05d A deploy that rolls itself back *(planned)*
- analysis run — Act XI · 05d A deploy that rolls itself back *(planned)*
- automated rollback — Act XI · 05d A deploy that rolls itself back *(planned)*
- SLO — Act XI · 05c A dashboard someone can read at 3 a.m. *(planned)*

### Phase 8 — after Act XI

Break it: Chaos Mesh incidents plus an expired intermediate, a CA rotation, a deleted image and a mutable tag, each written up

**Needs:**

- chaos experiment — Act XI · 07 Breaking it on purpose *(planned)*
- the five debugging questions — [Act V · 08 The debugging method — five questions in order](../course/act-05-kubernetes/08-debugging.md)
- RED — Act XI · 05c A dashboard someone can read at 3 a.m. *(planned)*
- alert — [Act XI · 05 An alert is a loop](../course/act-11-observability/05-an-alert-is-a-loop.md)
- certificate rotation — Act VIII · 07 The certificate that expired on a Saturday *(planned)*

### Phase 9 — after Act XII

eBPF depth: Cilium replaces kube-proxy, and Beyla adds request metrics to services nobody instrumented

**Needs:**

- kube-proxy replacement — Act XII · 04 Cilium's datapath, opened *(planned)*
- security identity — Act XII · 04 Cilium's datapath, opened *(planned)*
- eBPF auto-instrumentation — Act XII · 05 Watching an app without touching it *(planned)*
- bpftool — Act XII · 02 What got loaded *(planned)*

### Phase 10 — after Act XII

Optional — Kafka through Strimzi: topics and users requested from team repos, mTLS, its CA in the shared bundle

**Needs:**

- operator — [Act VII · 09 Adding a kind](../course/act-07-workloads/09-adding-a-kind.md)
- CRD — [Act V · 06b Gateway API — who owns the front door](../course/act-05-kubernetes/06b-gateway-api.md)
- mTLS — [Act VIII · 06 The lock, opened](../course/act-08-trust/06-tls-opened.md)
- trust bundle — Act VIII · 07 The certificate that expired on a Saturday *(planned)*
- GitOps — [Act VII · 08b GitOps, which you have already built](../course/act-07-workloads/08b-gitops.md)

### Phase 11 — after Act XII

Optional — Backstage: a developer portal over the same repos and teams

**Needs:**

- identity provider — Act IX · 07 Logging in to the cluster *(planned)*
- ApplicationSet — Act X · 12b A repo per team *(planned)*
- GitOps — [Act VII · 08b GitOps, which you have already built](../course/act-07-workloads/08b-gitops.md)

## Concepts, by the lesson that introduces them


### Act I

| Lesson | Introduces |
|---|---|
| [Act I · 03 Building minihttp, the listening server](../course/act-01-one-machine/03-minihttp-server.md) | strace |

### Act II

| Lesson | Introduces |
|---|---|
| [Act II · 02b Routing protocols and BGP — who fills the table](../course/act-02-two-machines/02b-routing-and-bgp.md) | BGP |
| [Act II · 04 DNS — the distributed naming database](../course/act-02-two-machines/04-dns.md) | DNS |

### Act III

| Lesson | Introduces |
|---|---|
| [Act III · 02b conntrack — the kernel's flow table](../course/act-03-the-internet/02b-conntrack.md) | conntrack |
| [Act III · 04 HTTP](../course/act-03-the-internet/04-http.md) | reverse proxy |
| [Act III · 05 TLS](../course/act-03-the-internet/05-tls.md) | TLS |

### Act IV

| Lesson | Introduces |
|---|---|
| [Act IV · 01 Namespaces](../course/act-04-one-pretends-many/01-namespaces.md) | Linux namespace |
| [Act IV · 01b cgroups](../course/act-04-one-pretends-many/01b-cgroups.md) | cgroup |
| [Act IV · 03 iptables — the five hooks](../course/act-04-one-pretends-many/03-iptables-and-nat.md) | netfilter hooks |
| [Act IV · 03b Reading a ruleset you did not write](../course/act-04-one-pretends-many/03b-reading-a-ruleset-you-did-not-write.md) | nftables |
| [Act IV · 03c The stateful firewall](../course/act-04-one-pretends-many/03c-the-stateful-firewall.md) | stateful firewall, default-deny |
| [Act IV · 03e The transparent proxy](../course/act-04-one-pretends-many/03e-the-transparent-proxy.md) | transparent proxy, sidecar |
| [Act IV · 04 Overlay and VXLAN](../course/act-04-one-pretends-many/04-overlay-vxlan.md) | overlay |
| [Act IV · 05 Who does this for you](../course/act-04-one-pretends-many/05-who-does-this-for-you.md) | container runtime |
| [Act IV · 05c Who am I](../course/act-04-one-pretends-many/05c-who-am-i.md) | capability |
| [Act IV · 06 The kubelet's side](../course/act-04-one-pretends-many/06-the-kubelets-side.md) | CRI |

### Act V

| Lesson | Introduces |
|---|---|
| [Act V · 00 Why Kubernetes exists — the jobs you did by hand](../course/act-05-kubernetes/00-why-kubernetes.md) | cluster, node, control plane, Pod, kubectl |
| [Act V · 01 A cluster on your laptop — kind](../course/act-05-kubernetes/01-lab-with-kind.md) | kind, static Pod, DaemonSet, Deployment, crictl |
| [Act V · 01a Talking to the cluster — kubectl](../course/act-05-kubernetes/01a-talking-to-the-cluster.md) | kubeconfig, context, Kubernetes namespace |
| [Act V · 01b You ask, the cluster does — desired state](../course/act-05-kubernetes/01b-desired-state.md) | desired state, scheduler, taint, label, nodeSelector |
| [Act V · 01c What's in the cluster — objects and their forms](../course/act-05-kubernetes/01c-whats-in-the-cluster.md) | object, kind: field, schema |
| [Act V · 01d Who made it? — owners](../course/act-05-kubernetes/01d-who-made-it.md) | ReplicaSet, ownerReference, garbage collector |
| [Act V · 02 The Pod — one network namespace, shared](../course/act-05-kubernetes/02-pod-networking.md) | pin, pause |
| [Act V · 03 CNI — the veth-pair installer](../course/act-05-kubernetes/03-cni.md) | CNI, CNI plugin, IPAM |
| [Act V · 03a The node's end of the cable — one address on every veth](../course/act-05-kubernetes/03a-the-nodes-end-of-the-cable.md) | hostNetwork |
| [Act V · 03b Pod to Pod, across nodes](../course/act-05-kubernetes/03b-pod-to-pod.md) | flat network, podCIDR |
| [Act V · 04 Services and kube-proxy — what answers to a ClusterIP?](../course/act-05-kubernetes/04-services.md) | Service, ClusterIP, kube-proxy, selector, EndpointSlice |
| [Act V · 04b Where kube-proxy runs out of road — rules, coin flips and what replaces them](../course/act-05-kubernetes/04b-kube-proxy-limits.md) | nftables mode, IPVS, eBPF, Cilium, Hubble |
| [Act V · 05 CoreDNS — /etc/hosts for the cluster](../course/act-05-kubernetes/05-coredns.md) | CoreDNS, Corefile, search list, ndots |
| [Act V · 05b Service shapes — when a load-balanced VIP is the wrong answer](../course/act-05-kubernetes/05b-service-shapes.md) | headless Service, SRV record, sessionAffinity, NodePort, externalTrafficPolicy |
| [Act V · 06 Ingress — the front door](../course/act-05-kubernetes/06-ingress.md) | Ingress, Ingress controller, Secret, admission webhook |
| [Act V · 06b Gateway API — who owns the front door](../course/act-05-kubernetes/06b-gateway-api.md) | Gateway API, GatewayClass, Gateway, HTTPRoute, CRD, reconciliation |
| [Act V · 06c Splitting traffic by weight](../course/act-05-kubernetes/06c-traffic-split.md) | annotation, weight, canary |
| [Act V · 07 Network Policy — a filter table someone else has to enforce](../course/act-05-kubernetes/07-network-policy.md) | NetworkPolicy, ingress / egress, netfilter queue |
| [Act V · 07b The four shapes of a NetworkPolicy — where the meaning lives in the indentation](../course/act-05-kubernetes/07b-policy-shapes.md) | peer, namespaceSelector, ipBlock, kubernetes.io/metadata.name |
| [Act V · 08 The debugging method — five questions in order](../course/act-05-kubernetes/08-debugging.md) | the five debugging questions |
| [Act V · 08b A shell beside the app — ephemeral containers](../course/act-05-kubernetes/08b-kubectl-debug.md) | ephemeral container, PID namespace, profile, subresource |
| [Act V · 08c A copy of the Pod — when there's nothing to attach to](../course/act-05-kubernetes/08c-debug-copy.md) | --copy-to, --keep-labels |
| [Act V · 08d A shell on the node — debug profiles](../course/act-05-kubernetes/08d-debug-node.md) | /host and chroot, privileged |

### Act VI

| Lesson | Introduces |
|---|---|
| [Act VI · 07 Taking a node out of service](../course/act-06-control-plane/07-node-maintenance.md) | PodDisruptionBudget |

### Act VII

| Lesson | Introduces |
|---|---|
| [Act VII · 03 Who decides a container is working](../course/act-07-workloads/03-probes.md) | probes |
| [Act VII · 05 Configuration, and where a secret actually ends up](../course/act-07-workloads/05-configuration.md) | ConfigMap |
| [Act VII · 08 Shipping a set of objects](../course/act-07-workloads/08-shipping-a-set-of-objects.md) | Helm, Kustomize |
| [Act VII · 08b GitOps, which you have already built](../course/act-07-workloads/08b-gitops.md) | GitOps |
| [Act VII · 08c When the chart is not yours](../course/act-07-workloads/08c-when-the-chart-is-not-yours.md) | cert-manager |
| Act VII · 08d Argo CD — the reconciler someone else wrote *(planned)* | Application, app of apps, sync wave, prune |
| Act VII · 08e Terraform — desired state with no controller *(planned)* | Terraform, Terraform state, plan, provider, module |
| [Act VII · 09 Adding a kind](../course/act-07-workloads/09-adding-a-kind.md) | operator |
| [Act VII · 10 Choosing the number](../course/act-07-workloads/10-choosing-the-number.md) | HorizontalPodAutoscaler |

### Act VIII

| Lesson | Introduces |
|---|---|
| [Act VIII · 05 A claim someone else vouched for](../course/act-08-trust/05-certificates.md) | certificate |
| [Act VIII · 06 The lock, opened](../course/act-08-trust/06-tls-opened.md) | mTLS |
| Act VIII · 07 The certificate that expired on a Saturday *(planned)* | intermediate CA, certificate rotation, trust bundle |

### Act IX

| Lesson | Introduces |
|---|---|
| [Act IX · 01 Who are you, and what may you do](../course/act-09-identity/01-authn-vs-authz.md) | authentication vs authorization |
| [Act IX · 03 Taking the credential apart](../course/act-09-identity/03-jwt.md) | JWT |
| [Act IX · 04 Trusting a token you did not issue](../course/act-09-identity/04-verifying-a-token.md) | token verification |
| [Act IX · 05 Delegation without handing over a password](../course/act-09-identity/05-oauth2-and-oidc.md) | OIDC |
| [Act IX · 06 Two ways to write down a permission](../course/act-09-identity/06-rbac-and-abac.md) | RBAC |
| Act IX · 07 Logging in to the cluster *(planned)* | structured authentication, identity provider, kubelogin, groups claim |

### Act X

| Lesson | Introduces |
|---|---|
| [Act X · 02 When the kernel says no](../course/act-10-cluster-security/02-the-kernel-says-no.md) | seccomp |
| [Act X · 03 A default that refuses](../course/act-10-cluster-security/03-a-default-that-refuses.md) | Pod Security Admission |
| Act X · 03b Debugging a locked-down Pod *(planned)* | auth can-i --subresource, debug permissions |
| [Act X · 04 Deciding before it exists](../course/act-10-cluster-security/04-deciding-before-it-exists.md) | ResourceQuota |
| [Act X · 05 Policy as a product](../course/act-10-cluster-security/05-policy-as-a-product.md) | Kyverno |
| [Act X · 08 What you shipped](../course/act-10-cluster-security/08-what-you-shipped.md) | image scanning |
| [Act X · 08b Who says so](../course/act-10-cluster-security/08b-who-says-so.md) | image signing |
| Act X · 09b A proxy beside every Pod *(planned)* | service mesh, workload identity, PeerAuthentication, mesh request counters |
| Act X · 09c When the sidecar bites *(planned)* | native sidecar, protocol detection, ambient mode |
| Act X · 09d What the mesh is for *(planned)* | traffic split, retry and timeout, fault injection |
| [Act X · 10 Seeing it happen](../course/act-10-cluster-security/10-seeing-it-happen.md) | audit log, runtime detection |
| Act X · 12 Many teams, one cluster *(planned)* | tenancy, per-namespace grant, expiring access, generate rule |
| Act X · 12b A repo per team *(planned)* | ApplicationSet, AppProject |

### Act XI

| Lesson | Introduces |
|---|---|
| [Act XI · 02 Copying it off the node](../course/act-11-observability/02-copying-it-off-the-node.md) | log shipping |
| [Act XI · 03 A number a process keeps](../course/act-11-observability/03-a-number-a-process-keeps.md) | metric |
| [Act XI · 04 The loop that scrapes](../course/act-11-observability/04-the-loop-that-scrapes.md) | scrape loop |
| [Act XI · 04b The cost of one label](../course/act-11-observability/04b-the-cost-of-one-label.md) | cardinality |
| [Act XI · 05 An alert is a loop](../course/act-11-observability/05-an-alert-is-a-loop.md) | alert, error budget |
| [Act XI · 05b A panel is a query](../course/act-11-observability/05b-a-panel-is-a-query.md) | panel |
| Act XI · 05c A dashboard someone can read at 3 a.m. *(planned)* | RED, USE, dashboard variable, dashboard as code, SLO |
| Act XI · 05d A deploy that rolls itself back *(planned)* | progressive delivery, analysis run, automated rollback |
| [Act XI · 06 Which request was slow](../course/act-11-observability/06-which-request-was-slow.md) | trace |
| Act XI · 06b One request across three signals *(planned)* | OpenTelemetry Collector, trace store, exemplar, ServiceMonitor |
| Act XI · 07 Breaking it on purpose *(planned)* | chaos experiment |

### Act XII

| Lesson | Introduces |
|---|---|
| Act XII · 01 Watching without stopping *(planned)* | bpftrace, kprobe and tracepoint |
| Act XII · 02 What got loaded *(planned)* | BPF program, BPF map, verifier, bpftool |
| Act XII · 03 A packet dropped before iptables sees it *(planned)* | XDP, tc hook |
| Act XII · 04 Cilium's datapath, opened *(planned)* | kube-proxy replacement, security identity |
| Act XII · 05 Watching an app without touching it *(planned)* | eBPF auto-instrumentation, uprobe |
| Act XII · 06 The limits *(planned)* | BTF, CAP_BPF |
