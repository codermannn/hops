# The capstone route, step by step

*The design and its reasons are in [`capstone-plan.md`](capstone-plan.md); this
file is the order you do it in. Nothing here is built yet.*

The course and the platform grow together. Each **stage** pairs a stretch of reading with the
short tutorials (**primers**) and the **cards** that build on it. Every card becomes a card on your
board, so the board tracks the course and the platform at once.

## How this keeps you going

1. **Every card is one sitting** (about two hours at most) and ends in something you can see: an
   output, a merged PR, a page that loads, a green check.
2. **A card still open after two sittings is too big.** Split it; that is a kanban skill (K4), not
   a failure.
3. **At most two cards in progress**: one reading card and one building card.
4. **Stuck for a whole sitting?** Mark the card *Blocked*, ask in chat, and pull the next card.
5. **Start of a sitting:** take the top card in *Ready*. **End:** move the card, and leave one line
   on it saying where you stopped.
6. **Reading cards are one lesson each**, added to the board when you start that act, not all at
   once. A backlog of 150 cards hides the next step.
7. **Three checkpoints (★) are finished showcases on their own.** If life intervenes after any of
   them, what exists is complete, not abandoned.

## The primers

Brief tutorials, each about 600–1,200 words: the situation, the few ideas, do it once with real
output, and *Check yourself*. Each is written just before you need it, and published in the
site's **Capstone** section, beside the lessons you already read.

| Track | Primers |
|---|---|
| **GitHub** | G1 organisations · G2 Projects · G3 pull requests, rulesets and CODEOWNERS · G4 GitHub Actions · G5 GitHub Apps and tokens |
| **Kanban: managing change** | K1 the board · K2 a change, end to end · K3 written policies · K4 slicing work · K5 when the scope grows · K6 measuring flow · K7 retros · K8 releases and change records |
| **Delivery** | D1 CI strategies · D2 registry strategies · D3 Renovate · D4 Terraform in a team · D5 1Password for automation · D6 decision records |
| **Certificates** | C1 your own CA, step by step · C2 cert-manager and trust-manager in practice |
| **Kafka** | S1 Kafka in one sitting · S2 Strimzi: Kafka as Kubernetes objects |
| **Operations** | O1 incident write-ups · O2 presenting the platform |
| **Tools: crash courses** | T1 `make`, Homebrew and a Brewfile · T2 the docs site (MkDocs and Zensical) · T3 Redis · T4 gRPC, protobuf and `grpcurl` · T5 kustomize · T6 Helm charts and values · T7 image registries and digests · T8 `cosign`, SBOMs and Trivy · T9 `openssl` and certificates by hand · T10 Keycloak and OIDC tokens · T11 Prometheus, Loki and Tempo queries · T12 PostgreSQL with CloudNativePG · T13 Istio objects (`PeerAuthentication`, `AuthorizationPolicy`) · T14 Chaos Mesh · T15 `jq` and `yq` |

Each kanban primer compares with Jira in a few lines, because Jira is what you use at work.

**Tools crash courses (T1 to T15)** teach what the project uses and the Kubernetes course does not.
Rules for each: **one page, 600 to 1,000 words**; written the first time the build uses the tool,
**from the commands that really ran** (Redis, for example, from `redis-cli` inside our `redis-cart`
Pod); four parts only: *what it is and why we use it*, *five commands with their real output*, *where
it sits in this project* (a path or a Makefile target), and *the three mistakes we made* (from the gap
log). They link to the lesson that goes deeper where the course has one, and say plainly where it has
none. They are the first thing a new reader of the repo is pointed to, from `getting-started.md`. The
order of writing follows the build, not this table.

---

## Stage A — Set up the workshop *(now, beside Act V)*

**Primers:** G1, G2, K1.

- [ ] **A1** Read G1. Choose the org name and create the org on github.com. — *done when* the org page exists; log entry 1.
- [ ] **A2** Run `! gh auth refresh -s project,admin:org`. — *done when* `gh auth status` lists both scopes.
- [ ] **A3** Create `platform-docs` with a README and `BOOTSTRAP-LOG.md`. — *done when* the log holds A1–A3.
- [ ] **A4** Read K1. Create the Project and its fields (Status, Phase, Size, Started, Finished). — *done when* an empty board shows five columns.
- [ ] **A5** Board view and column limits, on the website. — *done when* "In progress 0/2" shows.
- [ ] **A6** Put Act V's remaining lessons and Stage B's cards on the board. — *done when* your current lesson is *In progress*.
- [ ] **A7** The org's profile README: one paragraph on what this org is. — *done when* it shows on the org page.

## Stage B — Learn the change workflow *(beside Act IV 05–07 and Act VI)*

**Primers:** G3, K2, K3, D6, K7.

- [ ] **B1** A ruleset on `platform-docs`: changes to `main` only by PR. — *done when* a direct push is refused, and you have the error.
- [ ] **B2** Your first change by PR, with `Closes #n` in it. — *done when* the card moved to *Done* without you touching it.
- [ ] **B3** Turn on the Project's workflows: auto-add, closed → Done, merged → Done. — *done when* a new issue appears on the board by itself.
- [ ] **B4** Write each column's entry rule in the Project's README. — *done when* "Ready" and "Done" have one line each.
- [ ] **B5** Read D6. Decision record 0001: the org, the board, Terraform, pull-based deploys. — *done when* it is merged by PR.
- [ ] **B6** Read K7. Your first retro, three lines. — *done when* it is an issue in `platform-docs`.

## Stage C — Act VII (+ 08d, 08e) → phases 1 and 2 ★

**Primers:** K4 at the start; G4, D4, G5, D5 before C7; D1, D2, D3 before C15; K8 before C22.
CKA is in reach after this stage.

*Phase 1, the modern base:*

- [ ] **C1** `platform-infrastructure` with a kind config (three nodes, no default CNI) and `make up`. — *done when* three nodes are `NotReady` (predict why first).
- [ ] **C2** Cilium and Hubble in `make up`. — *done when* the nodes are `Ready` and `hubble observe` shows flows.
- [ ] **C3** Gateway API and Cilium's Gateway. The cluster is rebuilt without kube-proxy first, because the Gateway needs Cilium's replacement. — *done when* a test route answers from your Mac at `localhost:8080`.
- [ ] **C4** Online Boutique, upstream images pinned by digest (check `arm64` first). — *done when* the shop opens in your browser.
- [ ] **C5** Default-deny, then one allow rule per service. — *done when* the shop works and an unlisted Pod is refused.
- [ ] **C6** `make down && make up` from nothing. — *done when* the shop is back, and you know how long it took.

*Phase 2, the org:*

- [ ] **C7** HCP Terraform, a GitHub App for it, its key in 1Password. — *done when* an empty `plan` runs remotely.
- [ ] **C8** Import what you clicked in Stage B (`platform-docs` and its ruleset). — *done when* `plan` shows no changes.
- [ ] **C9** `teams.yaml` → the three teams. — *done when* they appear in the org.
- [ ] **C10** The other repos and their rulesets, through one module. — *done when* `plan` is clean.
- [ ] **C11** Terraform in CI: `plan` on every PR, `apply` on merge after approval. — *done when* a PR shows its plan as a comment.
- [ ] **C12** A nightly drift `plan`. — *done when* a ruleset you remove by hand makes it fail: VII 08e's use case, live.
- [ ] **C13** Argo CD in `make up`, with a root Application in `platform-gitops`. — *done when* the root app is *Synced*.
- [ ] **C14** Cilium, the Gateway and the shop move under Argo CD (pinned charts, sync waves). — *done when* `make up` is only kind plus Argo CD.
- [ ] **C15** Fork `frontend` into `team-storefront`. — *done when* it builds on your Mac.
- [ ] **C16** Shared workflow `v1`: test, multi-arch build, push to GHCR. — *done when* the image in GHCR lists two architectures.
- [ ] **C17** Add the Trivy scan, the cosign signature and the SBOM. — *done when* `cosign verify` names the shared workflow.
- [ ] **C17b** A local password-protected registry, joined to the kind network; `make mirror` copies each upstream Online Boutique image and CI's `frontend` from GHCR into it by digest, then scans and signs it. The shop deploys only from it. — *done when* no Pod in the shop pulls from `us-central1-docker.pkg.dev` or `ghcr.io`.
- [ ] **C17c** Mirror the system images (Cilium, Argo CD, Kubernetes, Argo CD's Redis) into our registry, and push the Cilium chart there as an OCI artefact, so a new node or a refresh needs no public registry. — *done when* a node created with no internet reaches `Ready`, and only GitHub is a live dependency (`platform/docs/dependencies.md`).
- [ ] **C18** `make release-frontend`: verify the signature, mirror, record the digest, open the PR (CI itself may not open pull requests: decision 0005). — *done when* a commit reaches `dev` with no YAML touched by you. **Done 2026-11-01** (digest `fb3004ac…`).
- [ ] **C19** The `promote` workflow, and CODEOWNERS on the prod overlay. — *done when* prod runs `dev`'s exact digest.
- [ ] **C19b** Three upgrade drills (**our own `frontend` drill done 2026-11-01**: footer change, CI, release command, rollout, `git revert` rollback and roll-forward, all with a passing purchase test): an upstream image (v0.10.6 to v0.10.7, as a PR), our own `frontend` (change a string, watch the digest travel to dev then prod, then roll back by revert), and a pull from the password-protected registry that fails without an `imagePullSecret` and works with one. — *done when* each has a write-up in `platform-docs` with the real `ImagePullBackOff` text.
- [ ] **C20** Renovate on every repo. — *done when* its first grouped PR arrives.
- [ ] **C21** Image cleanup that skips every digest still in use. — *done when* a dry run lists nothing that is deployed.
- [ ] **C22** ★ **Checkpoint 1.** Release `v0.1`: a README with a diagram, and a three-minute demo script.

Until Stage F, each team repo is one plain Argo CD Application in the root app. Stage F replaces
them with an ApplicationSet and AppProjects, after first showing what the plain version lets through.

## Stage D — Act VIII (+ 07) → phase 3

**Primers:** K5 (your scope just grew, so this is when it matters), C1, C2.

- [ ] **D1** The root CA with `openssl` on your Mac; its key into 1Password, then off the disk. — *done when* `openssl x509 -text` shows `CA:TRUE`, and the key exists only in 1Password.
- [ ] **D2** An intermediate, signed by the root, valid for one year. — *done when* `openssl verify` says `OK`.
- [ ] **D3** `make up` loads the intermediate's key with `op read`. External Secrets arrives in Act X, so this is the stopgap. — *done when* the Secret exists and nothing is in git.
- [ ] **D4** cert-manager and a CA ClusterIssuer, through Argo CD. — *done when* the issuer is `Ready`.
- [ ] **D5** A wildcard certificate on the shared Gateway; port 80 redirects. Optionally add the root to your Keychain (name-constrained; reversible). — *done when* the browser shows the lock, or you have accepted the one-host exception and `curl --cacert` works.
- [ ] **D6** trust-manager: one bundle in every namespace. — *done when* `curl https://…` from a Pod works without `-k`.
- [ ] **D7** Short leaf lifetimes. — *done when* you have watched one renew itself.
- [ ] **D8** Retro.

## Stage E — Act IX (+ 07)

**Primer:** K6.

- [ ] **E1** Cycle time and throughput from your board's dates (a small `gh` query, logged). — *done when* you can say your median card time.
- [ ] **E2** Add each team's Keycloak group name to `teams.yaml`. — *done when* it is merged.

## Stage F — Act X (+ 03b, 09b–09d, 12, 12b) → phases 4 and 5 ★

CKS is in reach after this stage.

*Phase 4, tenancy and access:*

- [ ] **F1** Keycloak through Argo CD, with the realm kept as code. — *done when* its admin page opens over HTTPS.
- [ ] **F2** The API server trusts Keycloak (kind config and CA mount, through `make up`). — *done when* you log in to `kubectl` as a storefront user.
- [ ] **F3** RoleBindings per team namespace. — *done when* the storefront user is refused in `checkout-dev`.
- [ ] **F3b** The `debugger` Role (`get pods`, `patch pods/ephemeralcontainers`, `create pods/attach`), bound to each team in its own `-dev` namespaces, and a `make debug POD=… NS=…` wrapper that sets the approved image and `--profile=restricted`. — *done when* Ana debugs `frontend` in `storefront-dev` and is refused in `checkout-dev`. (Tier 1, plan §4b.)
- [ ] **F3c** Try `--copy-to` and `debug node/…` as Ana. — *done when* you have both errors (`cannot create resource "pods"`, `cannot get resource "nodes"`), and you know why neither is granted.
- [ ] **F4** Argo CD login through Keycloak. — *done when* it shows your team.
- [ ] **F4b** A machine identity for the API: a ServiceAccount and a Role for the access-report job, and a token from `kubectl create token --duration=10m`. — *done when* the token lists Pods and is refused when it tries to delete a Deployment (plan §4b2, row 2).
- [ ] **F4c** Istio (minimal, sidecar) in the shop namespaces, installed by Argo CD; `PeerAuthentication: STRICT`. — *done when* a Pod without a sidecar is refused by a meshed service, and `istioctl` shows the workloads secured (row 4, first half). Check memory and Cilium's `socketLB.hostNamespaceOnly` first.
- [ ] **F4c2** An `AuthorizationPolicy` lets only `checkoutservice`'s ServiceAccount call `paymentservice`. — *done when* checkout charges, and `frontend` and an intruder Pod are refused with Istio's `RBAC: access denied` (row 4, second half).
- [ ] **F4d** Machine to machine: a Keycloak client-credentials token checked by Istio `RequestAuthentication` and an `AuthorizationPolicy` requiring a valid principal. — *done when* a request with the token succeeds and one with none, or the wrong audience, gets 401 (row 5).
- [ ] **F4e** A person through the same route: browser login through oauth2-proxy and Keycloak. — *done when* you reach the page after login and a bare `curl` gets 401 (row 6).
- [ ] **F4f** UIs on hostnames: Argo CD and Hubble get an `HTTPRoute` on the shared Gateway, and one `/etc/hosts` line makes `argocd.capstone.test` work in your browser (HTTPS after the certificate stage). — *done when* the Argo CD login page opens at `http://argocd.capstone.test:8080`.
- [ ] **F5** An ApplicationSet replaces the per-team Applications, with an AppProject each. — *done when* a ClusterRole pushed to `team-checkout` is refused.
- [ ] **F6** The access-request template → a PR adding an expiring RoleBinding. — *done when* the contractor has prod.
- [ ] **F7** The expiry job removes the grant from git, and Argo CD prunes it. — *done when* the access is gone, and git shows both steps.
- [ ] **F6b** Add a "Debug in prod" option to the access request: it adds the `debugger` Role in the `*-prod` namespace for 4 hours, and, where there is a second reviewer, the ruleset needs an approver who is not the requester (in the single-account reference build this is written down, not enforced). — *done when* Ben's `make debug` works on `payment` in `checkout-prod`. (Tier 2.)
- [ ] **F7b** The expiry job covers the debug grant, and the runbook deletes the Pod afterwards (an ephemeral container cannot be removed). — *done when* Ben is refused after 4 hours, the debug container is gone with the Pod, and git shows both steps.
- [ ] **F8** An audit policy. — *done when* you can quote the contractor's action from the audit log.
- [ ] **F8b** Add the debug rules to the audit policy: level `Request` on `pods/ephemeralcontainers`, `Metadata` on `pods/exec` and `pods/attach`, and `Request` on `create pods` in `platform-debug` (node debug creates a Pod, so the first three miss it). A policy change means rebuilding the cluster. — *done when* you can quote who, which Pod and which image for an allowed attempt **and** a refused one.

*Phase 5, hardening and supply chain:*

- [ ] **F9** Pod Security `restricted` on team namespaces; fix what breaks. — *done when* everything runs under it, and `make debug` still works.
- [ ] **F10** External Secrets with 1Password replaces D3's stopgap. — *done when* `make up` no longer touches the key.
- [ ] **F11** The image policies, in Audit. — *done when* you have read every report.
- [ ] **F12** The same policies in CI. — *done when* a bad manifest fails its PR.
- [ ] **F13** The image policies to Enforce. — *done when* an unsigned image is refused, and you have the error.
- [ ] **F13b** The debug-image policy (kind `Pod`, covers the subresource): only the approved `debug-tools` digest, Audit then Enforce, and the message names the fix. — *done when* `--image=alpine` is refused with that message and `make debug` is admitted.
- [ ] **F14** The certificate policies, Audit then Enforce. — *done when* a team's own Issuer is refused.
- [ ] **F15** Trivy Operator. — *done when* a report names a CVE in a running image.
- [ ] **F16** Falco. — *done when* a shell in a Pod raises an alert.
- [ ] **F16c** Tetragon in the cluster, exporting `process_exec` events for `*-prod` and `platform-debug`. — *done when* a command run through `kubectl exec` in a prod Pod appears with its arguments, Pod and namespace, and you have written down what it did not show (built-ins, the person).
- [ ] **F7c** The access report: when a grant expires, a scheduled job writes `platform/docs/access-log/<grant-id>.md` from the audit log and the Tetragon events for that window and opens it as a PR. — *done when* Ben's 4-hour grant has a report naming who, which Pods, and each command.
- [ ] **F16b** A Falco rule on a shell in a container running the debug image (the full `ghcr.io/<org>/debug-tools` name, registry included). — *done when* the alert names the Pod and container. Also run the stock "Terminal shell in container" rule once in your own terminal and log whether it fired (not yet tested).
- [ ] **F17b** Break-glass drill (tier 3): Priya requests node debug in `platform-debug`, two approvers who are not her, 1 hour (approvals not enforced in the single-account reference build). — *done when* the node shell works, the audit log shows who and which node, the node-debugger Pod is deleted, the grant expires, and the write-up is in `platform-docs`.
- [ ] **F17c** The diagnose drill, "on-call cannot debug prod": tell RBAC, an expired grant, the image policy and Pod Security apart by the error text, and "debug hangs" (a missing `pods/attach`). Then decision record "Who may debug, and how", which also settles what happens to break-glass when Kyverno is down. — *done when* both are merged.
- [ ] **F17** ★ **Checkpoint 2.** Release `v0.2`, and update the demo script. The demo adds the debug story in this order: Ana debugs and is refused next door; copy and node are refused; a wrong image is refused; `make debug` works and the default profile does not; Ben's grant works then expires; the audit line and the Falco alert; Priya's break-glass.

## Stage G — Act XI (+ 05c, 05d, 06b, 07) → phases 6, 7 and 8 ★

**Primer:** O1 before G12.

- [ ] **G1** Prometheus and Grafana (trimmed) through Argo CD. — *done when* Grafana opens, logged in through Keycloak.
- [ ] **G2** Loki. — *done when* a Pod's log is searchable.
- [ ] **G3** Tempo and the OpenTelemetry Collector. — *done when* one checkout request shows as a trace.
- [ ] **G3b** Kernel logs. Prometheus stores numbers, not log lines, so: ship `/dev/kmsg` to Loki (Grafana Alloy's kmsg source, from **one** node only, since kind nodes share one kernel), and turn the lines that matter into numbers: `node_vmstat_oom_kill` from node-exporter, and a Loki recording rule counting `Killed process` lines, sent to Prometheus. — *done when* the cart service's OOM kill (incident `oomkilled`) shows as a log line in Loki and as a rise in a Prometheus counter, and an alert fires on it.
- [ ] **G4** Dashboard 1, the shop (RED). — *done when* it is a file in git.
- [ ] **G5** Dashboard 2, the platform (USE, Argo CD sync, certificate expiry). — *done when* it is a file in git.
- [ ] **G6** Dashboard 3, the supply chain (running images, their age, CVEs). — *done when* it is a file in git.
- [ ] **G7** An SLO for checkout. — *done when* its error budget shows.
- [ ] **G8** Certificate alerts and the probe on what is served. — *done when* a test certificate near expiry fires the alert.
- [ ] **G9** An Argo Rollouts canary on `frontend`. — *done when* a good release steps through.
- [ ] **G10** A bad release. — *done when* it rolled itself back, and you did nothing.
- [ ] **G11–G18** One incident per card: five Chaos Mesh faults, an expired intermediate, a CA rotation, and a deleted image or a re-pushed tag. — *done when* each has a folder in `platform/docs/incidents/` with inject, symptom, diagnose, resolve, reset and prevent, all run for real (plan §4c).
- [ ] **G11b** The simple incidents first, before the Chaos Mesh ones: bad tag, bad config, OOMKilled, readiness never passes, Service selector typo, missing allow rule, CoreDNS at zero, Redis down. — *done when* `make incident NAME=…` reproduces each from a clean shop, and the resolve commands fix it.
- [ ] **G11c** Link each alert to its runbook (`runbook_url`). — *done when* a firing test alert opens its folder.
- [ ] **G19** ★ **Checkpoint 3: the showcase.** Release `v1.0`, and record a walkthrough.

## Stage K — Self-service for developers (after Stage F)

- [ ] **K1** A new service by pull request: an ApplicationSet turns each `apps/<team>/<name>/` folder into an Application. — *done when* adding a folder in a PR makes a Deployment appear with nobody touching the cluster.
- [ ] **K2** A database on demand: the CloudNativePG operator, and a `Cluster` object in a team's folder. — *done when* a PR adds a Postgres for the checkout team, with credentials in a Secret only that namespace can read.
- [ ] **K3** Limits on what a team can ask for: a quota and a Kyverno rule. — *done when* a request for 50 GiB of memory is refused with a message that says what is allowed.
- [ ] **K4** Optional: a preview environment per pull request. — *done when* opening a PR starts a copy of the storefront and closing it removes the copy.

- [ ] **K5** `make call` for developers: a `dev-client` Role (`get pods`, `create pods/portforward`) bound to each team in its `-dev` namespaces. — *done when* Ana calls `productcatalogservice` from her Mac and is refused on `checkoutservice` in `checkout-dev`, and the audit log shows both.
- [ ] **K6** A dev box: `make devbox NS=…` starts a Pod with `grpcurl`, `curl` and the protos in the team's dev namespace, allowed by a network rule (and the Istio policy). — *done when* a request from the box reaches a service, the same request from a Pod without the label is refused, and the box deletes itself on exit.

## Stage H — Act XII → phase 9

- [ ] **H1** Explain what Cilium's kube-proxy replacement did (the cluster has run without kube-proxy since C3): compare a Service's path with the Act V iptables version. — *done when* there are no `KUBE-` chains on a node, and you can say where the Service now lives (BPF maps).
- [ ] **H2** Beyla. — *done when* an uninstrumented service has request metrics.
- [ ] **H3** A write-up comparing before and after.

## Stage I — Optional: Kafka, then Backstage

**Primers:** S1, S2 before I1.

- [ ] **I1** Strimzi through Argo CD. — *done when* the operator is running.
- [ ] **I2** A single-node Kafka cluster (KRaft). — *done when* it is `Ready`.
- [ ] **I3** A team asks for a topic from its own repo (a `KafkaTopic`, which its AppProject allows). — *done when* the topic exists.
- [ ] **I4** A `KafkaUser` with mTLS and a topic ACL; Strimzi's ready-made test clients produce and consume. — *done when* messages flow, and another user is refused.
- [ ] **I5** Strimzi's CA goes into the shared trust bundle. — *done when* a client in another namespace connects with no hand-copied certificate.
- [ ] **I6** Kafka panels in Grafana. — *done when* consumer lag shows.
- [ ] **I7** An incident: Strimzi renews its CA and restarts the brokers in turn. — *done when* it is written up.
- [ ] **I8–I9** Backstage, if the memory allows: a catalogue of the org's repos, with a Keycloak login.

## Stage J — Finish

**Primer:** O2.

- [ ] **J0a** List every developer use case from the gap log, the demo script and the Makefile targets (plan §4c). — *done when* the list is in `platform/docs/how-to/index.md`.
- [ ] **J0b** One how-to page per use case, with commands and real output. — *done when* each page has been run once.
- [ ] **J0c** The cold-start test: clone into an empty folder and follow each page. — *done when* every failure is fixed in the page and the second run passes.
- [ ] **J1** The org's README: one diagram, what each repo is, and how to run it all.
- [ ] **J2** An index of the decision records.
- [ ] **J3** A five-minute recorded demo.
- [ ] **J4** A decision record titled "What I would change", the one interviewers ask about.

---

**Every stage ends with "Explain it".** Before a stage's last card closes, you answer its
questions in chat, the way you would in an interview. Stage C, for example:

- why pull-based deploys, not CI pushing to the cluster
- why build once and promote, not rebuild for prod
- tag against digest
- why Actions are pinned to a commit
- what breaks when everyone shares one CI workflow
