# Plan — building the capstone as a reference, to find what the course is missing

*Nothing here is built. This file is the method; the design is
[`capstone-plan.md`](capstone-plan.md) and the card order is [`capstone-route.md`](capstone-route.md).
Nothing is committed.*

## 0. What this is for

The reader will **not** build the capstone. Claude builds it, once, with the cluster on this laptop and the git and CI on real GitHub, as a
sophisticated enterprise-style repo set to read and learn from. Every time the build needs something
the course did not teach, was wrong about, or taught too late, that is a **gap**, logged with the real
error. The gaps become pass plans for each act, and then tickets.

```text
build a work package → log every friction in capstone-gaps.md → at the end of each stage,
group gaps by act → pass plan per act (approved first) → rebuild lessons → tickets
```

Three outputs: **the repo set** (to read), **the gap log** (the evidence), **the tickets** (§8).

## 1. Real GitHub, one private monorepo; the cluster is local

The cluster, the registry cache and every tool run on this Mac. The **git hosting and CI are real
GitHub**, so that pull requests, CODEOWNERS, branch protection, Actions and keyless signing are the
real thing, not copies. You create one private repo; I never create or change anything on GitHub
without asking first, command by command (the rule in `capstone-plan.md` §8). I use only your
personal account: never `kaluza-tech` or `kaluza-platform`.

| Real design (`capstone-plan.md`) | What this build does | Left as a difference |
|---|---|---|
| Eight repos in an org, teams | **one monorepo**, teams as CODEOWNERS paths (§1b) | repo-per-team isolation; GitHub teams (needs an org) |
| GitHub rulesets, Actions, GHCR, OIDC | the real ones, on the monorepo | whatever your plan does not include (§1c) |
| cosign keyless | real keyless, from the Actions run | none |
| 1Password | environment variables locally, Actions secrets in CI, External Secrets reading a Kubernetes Secret | `op read`, service accounts |
| HCP Terraform | OpenTofu with a local, git-ignored state | remote locked state |
| Renovate | config written and linted; no bot installed | the PRs it opens |

Each difference goes in the gap log as "differs from real".

### 1b. The monorepo

```text
<repo>/
├── .github/            workflows, CODEOWNERS, PR and access-request templates, rulesets as JSON
├── teams.yaml          the one list of teams, people and Keycloak group names
├── apps/
│   ├── storefront/     frontend, productcatalog, recommendation, ad, currency
│   └── checkout/       checkout, cart, payment, shipping, email
├── platform/
│   ├── infrastructure/ kind config, bootstrap, OpenTofu, the debug-tools image, Makefile
│   ├── gitops/         Argo CD root app, ApplicationSets, AppProjects, namespaces, RoleBindings
│   ├── services/       Helm values for shared services, every chart pinned
│   └── docs/           decision records, runbooks, incident write-ups, BOOTSTRAP-LOG.md
└── README.md
```

What the old repo names become: `team-storefront` → `apps/storefront/`, `team-checkout` →
`apps/checkout/`, `platform-gitops` → `platform/gitops/`, and so on. The cards and WP tables below
use the old names; read them as these paths.

**What a monorepo changes, honestly.** CODEOWNERS and the ruleset give path ownership, and Argo CD's
AppProject still limits each team's namespaces and cluster-scoped kinds. But an AppProject cannot
stop team A's PR from editing team B's folder: only CODEOWNERS review does. Lesson 12b ("a repo per
team") therefore gets a counter-case in the gap log, not a rewrite, and the CI is path-filtered so
one app's change builds only that app.

### 1c. The small things that make a repo enterprise-grade

Set once, as code (JSON in `.github/rulesets/`, applied with `gh api`, each command asked first):

| Area | Setting |
|---|---|
| `main` | protected by a ruleset: PR required (no approval count), conversations resolved, required checks, linear history, no force push, no deletion |
| Merging | squash only, branch deleted after merge |
| CI triggers | **checks run on `pull_request` only**, path-filtered, with `concurrency` so a new push cancels the old run. The only other triggers, each named in the workflow's header comment: `push` to `main` for publish and promote, `schedule` (drift, grant expiry, image cleanup), `workflow_dispatch` (manual promote) |
| Actions | token read-only by default, each job declares `permissions:`, actions pinned to a commit, approval needed for first-time contributors' runs |
| Secrets | none in git; scanning and push protection where the plan includes them |
| Hygiene | `CODEOWNERS` (documentation only), `SECURITY.md`, PR template, `.gitignore` for state and vendor, `pre-commit` with the same checks as CI |

****Answered:** the account is Free and the repo private, and GitHub refused the ruleset, so `main` is
not protected (decision 0001, gap G-011). The question below is kept for the record.

One thing needs your answer, because it depends on your account:**

1. **Which plan is your personal account on?** `gh` does not say. As of today, protected branches and
   CODEOWNERS enforcement on a **private** repo need a paid plan (Pro or above); rulesets on a free
   private repo are unconfirmed (I could not find a current page that says). If your account is Free,
   the options are: a **public** repo (every feature free, nothing secret in it, the shop is fake), or
   Pro for the month.
**No PR approvals.** There is one person, so approval rules cannot be shown and are dropped. A PR is
still required for `main`, with the checks required; `CODEOWNERS` stays as a written record of who owns
which path, not as an enforced review. Anything in the design that says "approved by someone other
than the requester" is written down in the decision record and **not enforced** here, and the gap log
says so.

Sources for the plan limits: GitHub's docs on protected branches and code owners
([about code owners](https://docs.github.com/en/enterprise-server@2.21/articles/about-code-owners),
[managing a branch protection rule](https://docs.github.com/en/enterprise-server@3.20/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/managing-a-branch-protection-rule)).
These are the Enterprise Server editions of the pages; I will confirm against github.com when the
repo exists, by trying to create the ruleset and reading the error.

### 1d. Keycloak: the real browser login stays, and your work login is left alone

Nothing about the Keycloak image blocks a browser sign-in; it serves the login page like any web
app. The limit is **my sandbox**: I cannot open a browser or a terminal with a pseudo-terminal.
`kubectl oidc-login` (the `kubelogin` plugin) opens a browser on the machine that runs it and waits
for the redirect on `localhost:8000`, so **you** run that one step in your own terminal and browser.
The build therefore has both:

- **Browser login, run by you**: `kubectl` as a storefront user, Argo CD and Grafana through
  Keycloak. I give you the exact commands, and the expected output, at the card's end. For the
  browser to trust `https://keycloak…`, your Keychain needs the root CA (card D5).
- **A test login, run by me**: a token fetched by `curl` from a client with "direct access grants"
  switched on, used only so my checks can run. The client is marked test-only in the realm file and
  is not present in the `v1.0` realm.

**Your work login is not at risk, because of how it is set up** (checked, without opening any
secret): your work kubeconfig calls `kubectl` with the `oidc-login` plugin, which is already
installed (`kubectl-oidc_login`, from the `kubelogin` formula). So **nothing needs installing**, and
I removed `kubelogin` from the install list. Keycloak and your work provider have different issuers,
and the plugin keeps one token cache file per issuer and client in `~/.kube/cache/oidc-login`
(30 files today), so ours cannot collide with or overwrite them. The capstone uses its own
kubeconfig, `~/.kube/kind/capstone`, and never edits `~/.kube/config`.

Three things would hurt, and none is done by this plan: `brew upgrade kubelogin` mid-project
(a new plugin version in the middle of your work), `kubectl oidc-login clean` (it deletes the
cache, so every work cluster asks you to log in again), and two logins at once (both try
`localhost:8000`, so do them one at a time).

**Default: the Keychain is not touched.** Browser steps use a one-host exception, and `curl` uses
`--cacert`. Adding the root to the Keychain is optional, offered once, and explained first.

**The risk if you do add it, and its fix.** For the browser to trust our HTTPS without a warning you would add our root CA to your
Keychain (card D5). A trusted private root can in principle vouch for **any** site. So the root is
made with **name constraints**, limited to `*.capstone.test`, and the install is a logged step with an
uninstall command at the end. If your Mac is managed and refuses the Keychain change, we skip it and
use `curl --cacert` and a browser exception for that one host instead.

The Keycloak side is a gap either way: the course has one mention of Keycloak and none of
`kubelogin`.

## 2. The lab: its own cluster, your context untouched

- A new kind cluster **`capstone`** (not `netlab`, not `dbglab`): 1 control-plane + 2 workers, no
  default CNI, the audit policy mounted. Its kubeconfig is its own file, `~/.kube/kind/capstone`.
- Every command passes `--kubeconfig ~/.kube/kind/capstone --context kind-capstone`. I never run
  `use-context`, and your `~/.kube/config` is never opened for writing.
- The monorepo is cloned to `~/repos/<repo-name>/`, outside this repo, from the private repo you
  create. This repo (`hops`) is never touched by the build except for the docs and, later, lessons.
- **Memory is the hard limit.** Docker has **7.7 GiB** (the plan assumed 10). Three nodes, Cilium,
  Argo CD, Keycloak and the observability stack do not fit together. Stages therefore run in
  **profiles** (`make up PROFILE=core|access|obs`), and I stop `netlab` and `dbglab` with
  `docker stop` (not delete) while the capstone runs. The reader can raise it. Rough need (estimates, measured at each
  checkpoint): 10 GiB runs `core` plus `access` together; 12 GiB also fits `obs` with little to spare.
  Docker Desktop: Settings → Resources → Memory; applying it restarts Docker, so stop the other labs first.

## 3. What you install, in advance (one list, grouped by when it is needed)

Run these in your own terminal (type `! <command>` here if you like). Each has a check, and I will
re-run the checks myself before every stage. Present today: `docker`, `kind`, `kubectl`, `helm`,
`tofu`, `terraform`, `gh`, `cilium`, `hubble`, `argocd`, `kustomize`, `jq`, `yq`, `openssl`.

| Needed for | Install | Check |
|---|---|---|
| Stage C (supply chain) | `brew install cosign trivy` (Trivy must not be 0.69.4 to 0.69.6; see below) | `cosign version`, `trivy --version` |
| Stage C (YAML) | `brew install yamllint` | `yamllint --version` |
| Stage F (policies) | `brew install kyverno` | `kyverno version` |
| Stage C (Terraform hygiene) | nothing: `tflint` is not in Homebrew, so `tofu fmt -check`, `tofu validate` and `trivy config` do the job | — |
| Stage C (workflow checks) | `brew install actionlint` | `actionlint -version` |
| Stage C (Renovate config lint) | `npm install -g renovate` (config validation only) | `renovate-config-validator --help` |
| Stage F (pre-commit) | `brew install pre-commit` | `pre-commit --version` |
| Stage G (load tests, optional) | `brew install k6` | `k6 version` |
| one-time, GitHub | `! gh auth refresh -s workflow,read:packages` (so pushes may include workflow files) | `gh auth status` lists them |
| not installing | 1Password CLI (`op`): replaced by environment variables (§1) | — |
| not installing | `istioctl`: only the mesh lessons, not the capstone | — |

**Trivy safety rule.** In March 2026 Trivy's own release pipeline was compromised: v0.69.4 to
0.69.6 were malicious, and most tags of the `aquasecurity/trivy-action` and `setup-trivy` GitHub
Actions were repointed to code that steals secrets
([advisory GHSA-69fq-xp46-6x23](https://osv.dev/vulnerability/GHSA-69fq-xp46-6x23); the details come
from secondary write-ups). So: install from Homebrew only (it checks the bottle's checksum), never
use those two Actions by tag, and in CI pin any scanner by commit or image digest. This becomes a
real example in the supply-chain lessons.

**Network.** From my sandbox only `github.com` answered; `ghcr.io`, `registry.terraform.io`, the
Helm repos and Sigstore were refused. So the build works from a **vendor step**: I write
`make vendor`, you run it once per stage in your terminal, and it pulls the charts (`helm pull`),
the images (`docker pull` → `kind load`) and the Terraform providers into a
git-ignored `vendor/` folder. After that I need no network. The stage lists below say which charts
and images each `make vendor` fetches, so you can see before you run it.

## 4. Method: a work package is predict → build → verify → log

1. **Predict** what the course lets you do, from its text (the pre-scan in §5 is the start).
2. **Build** it in the repo, from the lessons' own commands first, and only then from upstream docs.
   The moment I leave the lessons, that is a gap.
3. **Verify** with the card's *done when*, and real output.
4. **Log** every friction in `docs/capstone-gaps.md`:

| Field | Content |
|---|---|
| ID, work package | `G-014`, `WP6` |
| Kind | **missing** (never taught) · **wrong** (lesson says X, reality is Y) · **late** (needed before taught) · **sharp** (a trap nobody warns about) · **env** (arch, version, memory, network) |
| Evidence | the real command and error, quoted |
| Lesson that should own it | a path, or "new lesson" |
| Severity | blocks you · costs an hour · polish |

Rules carried over from the course: delete what I create in a lab cluster and say what is left; kill
processes by PID; no `kubectl -it`; no commit unless you say so, **each time**. That applies to the
capstone repos too, so the cadence is: at the end of a work package I show the diff summary and you
say "commit", and I make one commit on a branch. **Pushing and opening the PR are separate asks**; nothing outward-facing happens without a yes.

## 5. Coverage pre-scan: what the course teaches today

Files that mention a topic, per act (a rough count, not a verdict; Act XII is not written; 08d
Argo CD and 08e Terraform are planned; "Rollout" hits are mostly the ordinary word).

| Topic | Taught where today | Capstone use |
|---|---|---|
| Gateway API, Cilium, Hubble | Acts V–VII, X | WP2 |
| Argo CD | one file in VII | WP3 (08d planned) |
| ApplicationSet, AppProject, Terraform, Renovate, CI workflows, CODEOWNERS | **nowhere** | WP1, WP3, WP4, WP6 |
| cosign, Trivy, SBOM, Kyverno, Pod Security, Falco, audit policy | Act X only | WP4, WP8 |
| cert-manager | passing mentions in III, V, VII, VIII | WP5 |
| trust-manager | **nowhere** | WP5 |
| Keycloak, `kubelogin` | one mention in IX; kubelogin nowhere | WP6 |
| External Secrets | passing mentions in VII, X | WP8 |
| Prometheus | Act XI (9 files) | WP9 |
| Loki, OpenTelemetry, Tempo | thin in XI | WP9 |
| Chaos Mesh | **nowhere** | WP11 |

Expect most gaps in WP1, WP3, WP4 and WP6: that is where the course has nothing yet.

## 6. The work packages

Sizes: S under a session, M one session, L two or three. "You" = what only you can do.

| WP | Builds | Repos | Size | Profile |
|---|---|---|---|---|
| **0** | Gate 0: the installs in §3, `make vendor` for WP1–2, the `capstone` cluster config and a `make up` that does nothing else yet | `platform-infrastructure` | S | — |
| **1** | The monorepo skeleton and its rules (§1b, §1c): `teams.yaml`, CODEOWNERS, rulesets as JSON, PR and access-request templates, the first workflow (lint only, on PRs), OpenTofu for what the provider can manage; `BOOTSTRAP-LOG.md` and decision records 0001–0003 | `.github`, `platform-infrastructure`, `platform-docs` | M | core |
| **2** | Cluster base: kind, Cilium, Hubble, Gateway API, default-deny with one allow per service, Online Boutique by digest. Check `arm64` for every image (§9) | `platform-infrastructure`, `platform-gitops` | L | core |
| **3** | Argo CD from `platform-gitops`: root app, sync waves, Cilium, Gateway and the shop under it; `make up` becomes kind plus Argo CD | `platform-gitops` | M | core |
| **4** | Supply chain: shared workflows in `.github` (test, multi-arch build, Trivy, key-signed cosign, SBOM), a local password-protected registry that the cluster pulls from; CI pushes `frontend` to GHCR with the built-in token, and `make mirror` copies it and every upstream image into the local registry by digest, signed and scanned; the digest-bump PR to `dev`, `promote`; fork `frontend` into `team-storefront`; the `debug-tools` image; **three drills**: upgrade an upstream image (v0.10.6 → v0.10.7), upgrade our own `frontend`, pull from the password-protected registry without and with an `imagePullSecret` | `.github`, `team-storefront`, `team-checkout`, `platform-infrastructure` | L | core |
| **5** | TLS: own root CA (key out of the repo), intermediate, cert-manager, trust-manager bundle, HTTPS on the Gateway, short leaves, expiry alerts later | `platform-infrastructure`, `platform-gitops`, `platform-services` | M | core |
| **6** | Tenancy and access (people and machines, plan §4b2; Istio for mutual TLS and service authorization, self-service in stage K): Keycloak with the realm as code; API-server OIDC; RBAC per team; ApplicationSet plus AppProject per team (a ClusterRole from a team repo is refused); access-request PR → expiring RoleBinding; expiry job | `platform-gitops`, `platform-services`, `team-*` | L | access |
| **7** | Debug access: `capstone-plan.md` §4b, cards F3b–F17c (including the command log: Tetragon, the access report), all three tiers, the demo order, the Kyverno-outage decision | `platform-gitops`, `platform-infrastructure` | M | access |
| **8** | Hardening: Pod Security `restricted` (fix what breaks), the image and certificate policies in Audit then Enforce, the same policies in CI with `kyverno apply`, External Secrets, Trivy Operator, Falco | `platform-gitops`, `platform-services` | L | access |
| **9** | Observability (alerts link to runbooks): Prometheus, Grafana, Loki, Tempo and the Collector (trimmed), three dashboards as files, an SLO | `platform-services`, `platform-gitops` | L | obs |
| **10** | Progressive delivery: Argo Rollouts canary on `frontend`; a bad release rolls itself back | `team-storefront` | M | obs |
| **11** | Break it: the incident library (plan §4c): eight simple incidents, then five Chaos Mesh faults, an expired intermediate, a CA rotation, a deleted image, a re-pushed tag; each replayable with `make incident`, with diagnose and resolve commands run for real | `platform-docs` | L | obs |
| **12** | eBPF depth: inspect the kube-proxy replacement that has run since WP2; Beyla | `platform-infrastructure` | M | core |
| **13** | Finish: developer how-to guides for every use case with a cold-start test (plan §4c); org README with one diagram, decision-record index, `v0.1`/`v0.2`/`v1.0` tags, the demo script | all | S | — |

Kafka and Backstage (stage I) are **left out** of the reference build: they need memory the laptop
does not have, and they add little the other stages do not already teach. They stay described.

Each work package ends with a **harvest**: the new gap-log entries, grouped by act, **and the tools it used that the course does not teach (each becomes a crash course T1 to T15 in the route)**, and a one-line
verdict on whether the next package is still sensible.

## 7. Checkpoints where I stop and you read

- **After WP4**: the shop runs under Argo CD from images built and signed by our own pipeline
  (`v0.1`). You read the repo set so far, and the first gap harvest (Acts V–VII).
- **After WP8**: tenancy, debug access and hardening (`v0.2`). Harvest for Acts VIII–X.
- **After WP11**: observability and incidents (`v1.0`). Harvest for Act XI.
- **After WP13**: the whole gap log, closed.

Reading is in chat: I give you a tour per repo (tree, the three files that matter, one diagram),
not a link to open.

## 8. From gaps to course to tickets

1. **Gap log → act pass plans.** Gaps are grouped by the act that should own them. Each act gets a
   pass plan (the repo's own rule: *no lesson edit before the plan is approved*), and the rebuild
   follows the repo's usual order, ending with the lesson reviewer.
2. **Two kinds of ticket, both generated from files, never typed by hand:**

| Ticket | Made from | Fields |
|---|---|---|
| **Course ticket** | one per gap group per lesson: add, fix or reorder | the lesson path, the gap IDs, the quoted evidence, *done when* (reviewer passes, harness strict, figures within the act's range) |
| **Build ticket** | one per card in `capstone-route.md` | the card text, its *done when*, the phase, the size |

3. **Where they go.** First as Markdown under `docs/tickets/` (one file per ticket, so they can be
   read and edited here). Creating them as real issues in any GitHub repo is **outward-facing**, so it
   waits for your explicit yes.
4. The route's card numbering stays stable, so tickets never renumber.

## 9. Risks and what I do about them

| Risk | What I do |
|---|---|
| Not enough memory for a stage | profiles; stop the other labs; measure `docker stats` at each checkpoint and put it in the log; the plan's memory table (`capstone-plan.md` §9) gets real numbers |
| Online Boutique images have no `arm64` build (my check was inconclusive: the registry refused me) | `docker manifest inspect` in your terminal as part of `make vendor`; if missing, build from source in WP4, itself a useful gap |
| Your plan may not enforce protection or CODEOWNERS on a private repo | the question in §1c; the rules are written either way, and the gap log records what was enforced |
| Keycloak login needs a browser | you run the browser login; I use a test-only token (§1d) |
| The cluster pulls a private repo | Argo CD gets a deploy key or fine-grained token held as a Secret; a real gap, since the course never does it |
| A mistake in a public repo exposes it | nothing secret is ever written to git; keys are env vars; a pre-commit secret scan runs |
| Falco's stock terminal rule is untestable here | already logged; you test it once in a real terminal |
| A stage runs far longer than its size | a package open past three sessions is split, and the split is logged as a gap in the plan |
| The Kyverno-outage question (§4b check 12) | decided in WP7's decision record, not before |

## 10. Done means

- One monorepo whose every folder has a CODEOWNERS entry, a README saying what it holds and who
  changes it, a Makefile whose targets are the only way in, and decision records where a choice was
  made; `main` protected as far as the plan allows, and the CI triggers as in §1c.
- `make up` from nothing gives the shop under Argo CD, with the recorded time.
- The demo script runs end to end, including the debug story (`capstone-plan.md` §4b).
- Every "verify first" item in `capstone-plan.md` §11 is either checked or marked "could not, because".
- `capstone-gaps.md` is grouped by act, every entry has a lesson that owns it, and the tickets exist
  as files.

## 11. First steps once you say go

1. You answer the plan question in §1c, create the private repo (empty, no template), and tell me its
   name. Run the §3 installs and send me the check output.
2. I clone it, write `capstone-gaps.md` (empty template), the `capstone` kind config, the folder
   skeleton, the rulesets as JSON and `make vendor` for WP1–2, and show you all of it **before**
   anything is pushed or applied.
3. You say "push"; I ask before each `gh` command that changes GitHub. You run `make vendor` and
   `make up`; I take over from the running cluster.

## 12. Progress (kept current; read this first when resuming)

Repo: `lohiarahul/platform-capstone` (private, Apache-2.0), cloned at `~/repos/platform-capstone`.
Cluster: kind `capstone`, kubeconfig `~/.kube/kind/capstone`, context `kind-capstone`. Branches are
stacked PRs 1 to 7 (merge #7 with a merge commit); `main` is unprotected (free private repo).

| WP | State | Evidence |
|---|---|---|
| 0 Gate 0 | done | tools installed and checked; `make doctor`; Brewfile |
| 1 Repo skeleton | mostly | repo, lint on PRs, decisions 0001 to 0004, docs site (Zensical), `env.sh`; OpenTofu for GitHub not done (free plan cannot protect `main`) |
| 2 Cluster base | done | `make up` from nothing to a passing purchase in 6m36s (before registry and Argo CD were added to it); Cilium **1.20.3** without kube-proxy, upgraded from 1.19.9 through git; Gateway API v1.6.3; shop in 3 team namespaces; default-deny, one rule per call |
| 3 GitOps | done | Argo CD 3.5.5; 8 Applications `Synced` and `Healthy`; git heals a deleted Deployment and a hand-scale to 0 |
| 4 Supply chain | mostly | PRs 1 to 8 merged into `main` (`fd20592`); Argo CD follows `main`. Done: registry, mirror, pull secrets, shop only from our registry, frontend CI passes, **first publish on `main` succeeded: image `sha256:fb3004ac3ad287a1…`, signed and with an SBOM**. **Done: the frontend runs the CI-built, signed image from our registry; promotion is `make release-frontend`; a footer change went CI, signature check, mirror, release PR, rollout; `git revert` rolled it back and forward (PRs 9 to 11).** Not done: promotion to prod, upgrade drills, mirroring system images (C17c) |
| 5 Trust | partly | CA scripts verified (name constraint refuses example.com); cert-manager, trust-manager, HTTPS not done |
| 6 to 13 | not started | see section 6; design for Istio, people and machines, self-service, kernel logs, incidents, how-tos is in the plan |

**Rebuild from nothing** (registry, mirror, Cilium 1.20.3, Argo CD, the shop from git, purchase test): **9m27s**, exit 0.

**Versions:** rule is the newest stable release at least 14 days old (`make versions`, `platform/docs/versions.md`). Kubernetes is 1.37.0, the newest node image kind v0.33.0 ships (upstream has 1.37.2).

**Working rules learned the hard way:** run git as `git -C <path>` and use absolute paths (the shell's
working directory drifts); use `command kubectl --kubeconfig ... --context ...`; single-line `-m`
flags for commits; no `rm` (denied): use `mv`; the user's global `ask` rules prompt for `git commit`
and `git * main`; the sandbox proxy variables must be cleared when creating the cluster (the Makefile
does it); `gh pr merge` is denied for the assistant, so the user merges.

**Open gaps** are in `docs/capstone-gaps.md` (G-001 to G-027 so far).
