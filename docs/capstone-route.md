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

Each kanban primer compares with Jira in a few lines, because Jira is what you use at work.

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
- [ ] **C3** Gateway API and Cilium's Gateway. — *done when* a test route answers from your Mac.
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
- [ ] **C18** The bot's digest PR to `dev`. — *done when* a commit reaches `dev` with no YAML touched by you.
- [ ] **C19** The `promote` workflow, and CODEOWNERS on the prod overlay. — *done when* prod runs `dev`'s exact digest.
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
- [ ] **D5** A wildcard certificate on the shared Gateway; port 80 redirects. Add the root to your Keychain. — *done when* the browser shows the lock.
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
- [ ] **F4** Argo CD login through Keycloak. — *done when* it shows your team.
- [ ] **F5** An ApplicationSet replaces the per-team Applications, with an AppProject each. — *done when* a ClusterRole pushed to `team-checkout` is refused.
- [ ] **F6** The access-request template → a PR adding an expiring RoleBinding. — *done when* the contractor has prod.
- [ ] **F7** The expiry job removes the grant from git, and Argo CD prunes it. — *done when* the access is gone, and git shows both steps.
- [ ] **F8** An audit policy. — *done when* you can quote the contractor's action from the audit log.

*Phase 5, hardening and supply chain:*

- [ ] **F9** Pod Security `restricted` on team namespaces; fix what breaks. — *done when* everything runs under it.
- [ ] **F10** External Secrets with 1Password replaces D3's stopgap. — *done when* `make up` no longer touches the key.
- [ ] **F11** The image policies, in Audit. — *done when* you have read every report.
- [ ] **F12** The same policies in CI. — *done when* a bad manifest fails its PR.
- [ ] **F13** The image policies to Enforce. — *done when* an unsigned image is refused, and you have the error.
- [ ] **F14** The certificate policies, Audit then Enforce. — *done when* a team's own Issuer is refused.
- [ ] **F15** Trivy Operator. — *done when* a report names a CVE in a running image.
- [ ] **F16** Falco. — *done when* a shell in a Pod raises an alert.
- [ ] **F17** ★ **Checkpoint 2.** Release `v0.2`, and update the demo script.

## Stage G — Act XI (+ 05c, 05d, 06b, 07) → phases 6, 7 and 8 ★

**Primer:** O1 before G12.

- [ ] **G1** Prometheus and Grafana (trimmed) through Argo CD. — *done when* Grafana opens, logged in through Keycloak.
- [ ] **G2** Loki. — *done when* a Pod's log is searchable.
- [ ] **G3** Tempo and the OpenTelemetry Collector. — *done when* one checkout request shows as a trace.
- [ ] **G4** Dashboard 1, the shop (RED). — *done when* it is a file in git.
- [ ] **G5** Dashboard 2, the platform (USE, Argo CD sync, certificate expiry). — *done when* it is a file in git.
- [ ] **G6** Dashboard 3, the supply chain (running images, their age, CVEs). — *done when* it is a file in git.
- [ ] **G7** An SLO for checkout. — *done when* its error budget shows.
- [ ] **G8** Certificate alerts and the probe on what is served. — *done when* a test certificate near expiry fires the alert.
- [ ] **G9** An Argo Rollouts canary on `frontend`. — *done when* a good release steps through.
- [ ] **G10** A bad release. — *done when* it rolled itself back, and you did nothing.
- [ ] **G11–G18** One incident per card: five Chaos Mesh faults, an expired intermediate, a CA rotation, and a deleted image or a re-pushed tag. — *done when* each has a write-up in `platform-docs`.
- [ ] **G19** ★ **Checkpoint 3: the showcase.** Release `v1.0`, and record a walkthrough.

## Stage H — Act XII → phase 9

- [ ] **H1** Cilium replaces kube-proxy (rebuild). — *done when* there are no `KUBE-` chains, and the shop works.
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
