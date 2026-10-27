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
| `platform-infrastructure` | Terraform for the org itself; the kind config and bootstrap script | platform team |
| `platform-gitops` | Argo CD bootstrap, ApplicationSets, AppProjects, namespaces, quotas, RoleBindings, prod grants | platform team; teams by PR |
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
| Registry | **GHCR** (`ghcr.io/<org>`) | Harbor: too heavy for 16 GB; Docker Hub: rate limits |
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
5. A bot opens a PR that sets the **digest** in the team's `dev` overlay; it merges itself when the
   checks pass, and Argo CD rolls it out.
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

- images only from `ghcr.io/<org>/` and a short list of named upstream registries
- every image by **digest**; no `:latest`, no bare tags
- every `ghcr.io/<org>/` image carries a cosign signature from **the shared workflow on `main`**:
  a laptop build, or a fork's, is refused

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
| 4 | X | Tenancy and access: Keycloak logins mapped to team RBAC, a repo per team held in by AppProjects, prod on request, audit dashboard |
| 5 | X | Hardening and supply chain: Pod Security restricted, the image and certificate policies of §3–4 (Audit → Enforce), Trivy Operator, Falco |
| 6 | XI | Observability: Prometheus, Grafana, Loki and Tempo, dashboards of your own, an SLO, certificate-expiry and running-image panels |
| 7 | XI | Progressive delivery: Argo Rollouts canary on `frontend`, rolled back by the SLO |
| 8 | XI | Break it: Chaos Mesh incidents plus an expired intermediate, a CA rotation, a deleted image, a mutable tag; each written up |
| 9 | XII | eBPF depth: Cilium replaces kube-proxy; Beyla adds metrics to services nobody instrumented |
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

- Online Boutique's upstream images have `arm64` builds (the registry was blocked from this sandbox). If not, every service is built by our own multi-arch pipeline.
- HCP Terraform's free plan still covers this size of org.
- The reader's 1Password plan has service accounts (External Secrets and CI need one); if not,
  env vars only.
- GitHub's hosted `arm64` runners are free for public repos; if not, `buildx` with emulation.
- How many auto-add workflows the free GitHub plan gives a Project.
- `registry.terraform.io` and GHCR are reachable from this sandbox, or the reader runs those steps.
- keycloak-config-cli (realm as code, applied by Argo CD) works with the Keycloak version we pin.
- Whether a pull-through cache earns its memory, or the node's image cache is enough.
