# Plan: teaching the platform's tools (consolidated, 3 Nov 2026)

*A plan, not a pass plan. No lesson is edited until the reader approves a wave's pass plan (`hops/CLAUDE.md`). Nothing is
committed. The capstone cluster is torn down; the reader is doing the nft and eBPF course (`~/repos/nft`) first, and this
course resumes after that.*

## 1. The goal

When the reader reaches the capstone there is **no unknown box**. For any tool in it they can say: what it is for, where it
is configured, how to look inside it, and how it fails, well enough to debug the capstone or build an app on it.

## 2. What must not be lost (pedagogy and flow)

### 2a. The recipe every page keeps (from Acts I-IV, and the Gateway API lesson as the model)

| Step | Kept in a full lesson | Kept in a card (shorter, never dropped) |
|---|---|---|
| The wall: a situation someone hits at work | yes, first | yes, one paragraph |
| A map of the things (what exists, how many, where, how to list) | yes | yes: the card **is** a map, so it comes first |
| By hand: the mechanism built from what the reader already knows | yes | a six-line version, or "this is Act N's loop" |
| **Predict first** (a harness rule) | yes | yes, on one real output |
| Look: real output, every flag explained | yes | yes |
| Name the real tool **last** | yes | yes |
| Break it so it still exits 0, read the symptom | yes | yes, one break |
| Tear down | yes | n/a if nothing was created |
| Check yourself, You understand this when, **New words** (at most five), **Where you are now** | yes | yes |

A card is therefore a **short lesson with the same bones**, not a reference table. If a card cannot predict-first or
break something, it is the wrong shape and becomes a lesson.

### 2b. The seven reader patterns (`docs/learning-preferences.md`), applied

| Pattern | Rule for every Part 2 page |
|---|---|
| 1 Map before behaviour | Start with what exists, how many, where, how to list; look-alikes side by side |
| 2 No "it just knows" | Name the chain: who writes the fact, where it is kept, who reads it |
| 3 Run it, every token meaningful | Every flag and number explained; output is real, never described |
| 4 Why this one? | One sentence on why not the obvious alternative |
| 5 Low density | One idea per sentence. Lesson about 1,800 words, card about 600; split rather than grow |
| 6 No setup carried | Repeat the one command a section depends on, including `--kubeconfig "$KUBECONFIG" --context kind-capstone` |
| 7 Only in this chat | Delivered here, with a small table or diagram and real output; never "see the file" |

### 2c. Flow rules (so the course does not fragment)

1. **Appended, never inserted.** Acts I-XI are not edited by this plan. Part 2 is Acts XII-XVI after Act XI.
2. **Each page's closing question is the next page's wall**, as in the existing acts.
3. **Each act has the same three layers:** a README chain ending in "What breaks here", a recall-only `test-yourself`, and
   `diagnose` symptom drills (drawn from the capstone's 50-entry gap log).
4. **Prerequisites are explicit and acyclic** (`needs` and `unlocks` in `data/curriculum.json`; the harness rule
   `curriculum.acyclic` and `curriculum.order`). A tool page may only use what an earlier page taught. Every acronym is
   spelled out.
5. **Each act ends with a capability line** ("You leave able to…"), like the README table.
6. **Reader leads:** the reader reads, confusions are checked against `learning-preferences.md`, a pass plan is approved, then
   the work, then the `lesson-reviewer` agent, then the reader rereads.
7. Run `gen_figures.py` before and after each edit; `python3 -m harness --strict` must pass.

## 3. What exists today

| Fact | Source |
|---|---|
| Acts I-XI are built. 20 lessons planned inside them are not written (VII 08d/08e, VIII 07, IX 07, X 03b/09b-d/12/12b, XI 05c/05d/06b/07). Under this plan those lessons move into Part 2 | `docs/curriculum.md` |
| Of about 48 platform tools: 16 taught, 13 partly taught, about 20 not taught | coverage map, 2 Nov |
| Acts I-IV need no cluster: one privileged container, or nothing | pedagogy analysis |
| Best tool template: Act XI `04-the-loop-that-scrapes` (build a six-line loop, break it four ways, then name Prometheus). Worst: Act X `05-policy-as-a-product` (two rival products first, 3.5x the word budget). Rule: one tool per lesson | pedagogy analysis |
| 50 real gaps, each with its symptom, are ready drill material | `docs/capstone-gaps.md` |
| The mesh plan says sidecar; the platform ran ambient | coverage map |

## 4. The structure: Part 2, five acts, organised by the question asked when something breaks

| Act | The question | Spine map page |
|---|---|---|
| **XII Where did my request go?** | the path from browser to Redis and back | A0 |
| **XIII Why is the cluster showing this, not what I committed?** | a change from commit to Pod | B0 |
| **XIV Why was I told no?** | identity, policy, secrets, certificates | C0 |
| **XV What is it doing right now?** | metrics, logs, traces, alerts | D0 |
| **XVI What would a staff engineer decide?** | judgement pages built on real events from this build | none |

Each tool lives in the act where its failure shows up. **eBPF is not taught here** (the reader's nft/eBPF course covers it).

## 5. Page shapes

| Shape | Size | Use |
|---|---|---|
| Tool lesson | about 1,800 words | a tool with a mechanism worth building by hand: the full recipe |
| Card | about 600 words | a tool the reader operates but need not rebuild: the same bones, shorter, with **six questions** (see 7) |
| Spine map | about 1,500 words | one real path through the capstone, hop by hop, naming the object that configures each hop |
| Drill set | per act | symptom-first on-call tickets from the gap log, stock tools only |
| Staff page | about 1,500 words | a judgement skill taught through one real event |

## 6. Core path and depth path

"Ready for the capstone" does not need every page. **Core** pages remove every unknown box; **Depth** pages grow a staff
engineer. The reader may take Core first.

### Act XII: Where did my request go?

| Page | Kind | Path | The wall | Lab |
|---|---|---|---|---|
| A0 The shop on one page | map | Core | "Checkout is slow. Where could it be?" | none |
| A1 A cluster you cannot change later | lesson | Core | "The API server must accept our sign-in, but the cluster is built" (CNI, kube-proxy mode, audit policy and OIDC flags are fixed at creation) | one kind node |
| A2 The front door on Cilium | lesson | Core | "Two teams share one front door; one broke the other's route" | one kind node |
| A3 Cilium from the inside | card | Core | "A Service does not answer. What does Cilium believe?" | recorded |
| A4 The sidecar moved to the node | lesson | Core | "Every service must prove who it is and we may not change the apps" (Act IV 03e, then ztunnel and mTLS) | Docker + recorded |
| A5 Who may call whom | lesson | Core | "Only the frontend may call checkout" | recorded |
| A6 Cards: Hubble, CiliumNetworkPolicy, Redis | cards | Core | "What are these boxes and how do I see each one?" | Docker / recorded |
| A7 A WAF by hand | lesson | Depth | "Someone is sending `' OR 1=1` to the product page" | Docker |
| A8 The shop's wire protocol (gRPC) | lesson | Depth | "`grpcurl` says the server does not support reflection" (G-035) | Docker |

### Act XIII: Why is the cluster showing this?

| Page | Kind | Path | The wall | Lab |
|---|---|---|---|---|
| B0 One change, commit to Pod | map | Core | "I merged, and nothing changed" | none |
| B1 Argo CD | lesson | Core | "Argo says OutOfSync and I did not touch it" (builds on VII 08b) | one kind node |
| B2 Many teams, one Argo (ApplicationSet, AppProject) | lesson | Core | "Team B must not deploy into Team A's namespace" | Docker + recorded |
| B3 Cards: Kustomize overlays, the generators, Helm values | cards | Core | "One file regenerates the config and silently dropped the WAF" | Docker |
| B4 Images you can trust (digests, mirror, pull secret, cosign verify) | lesson | Core | "The pull fails with `UNAUTHORIZED` though the image exists" (G-019, G-038, G-046) | Docker |
| B5 Canary by hand, then Argo Rollouts | lesson | Depth | "Roll out to 10% and undo it on errors" | Docker + recorded |
| B6 Scanning what runs (CLI and the operator pattern) | lesson | Depth | "A CVE was published after we shipped" (and why we removed the in-cluster scanner: capacity) | Docker |

### Act XIV: Why was I told no?

| Page | Kind | Path | The wall | Lab |
|---|---|---|---|---|
| C0 One refusal | map | Core | "`Forbidden` and I do not know by whom" | none |
| C1 Signing in to the API server (Keycloak, OIDC, kubelogin) | lesson | Core | "I can sign in to Argo but not to `kubectl`" | Docker |
| C2 Kyverno at work (the exception ladder, offline tests, fail-open or fail-closed) | lesson | Core | "Every Pod create is refused while the policy engine restarts" (G-006) | Docker |
| C3 External Secrets | lesson | Core | "The Secret is not in git and the Pod needs it" | one kind node |
| C4 Certificates (cert-manager, trust-manager) | lesson | Core | "A certificate expired and half the cluster stopped trusting it" | Docker + one node |
| C5 Cards: RBAC from `teams.yaml` and time-bound grants | card | Core | "Production access for one hour" | recorded |

### Act XV: What is it doing right now?

| Page | Kind | Path | The wall | Lab |
|---|---|---|---|---|
| D0 One signal | map | Core | "Is it slow, and for whom?" | none |
| D1 Prometheus rules you can test (`promtool`) | lesson | Core | "The alert never fired when it should have" | Docker |
| D2 Alertmanager (routing, grouping, inhibition) | lesson | Core | "Eight alerts fired and nobody was told" | Docker |
| D3 Traces (Tempo, OpenTelemetry) | lesson | Core | "Which hop made it slow?" | Docker |
| D4 Cards: node-exporter and kube-state-metrics, Alloy, Grafana as code, Beyla, Falco, Tetragon | cards | Core | "What produces each number or line?" | Docker / recorded |
| D5 Service level objectives and burn-rate alerts | lesson | Depth | "How bad is it, in terms of the promise we made?" | Docker |

### Act XVI: What would a staff engineer decide? (all Depth)

Failure domains and blast radius; fail open or fail closed; the restart storm (a blameless incident review of 3 Nov);
capacity and cost; writing a decision down; generated config and drift; tenancy and quotas; promotion and rollback. Each
uses a real event from this build, so nothing is invented.

### Totals

About 19 lessons, 16 cards, 4 maps, 8 staff pages, 5 drill sets, and the gate: **about 52 pages**. **Core is about 28.**
That is large for one reader. The reader can stop after Core and still meet no unknown box.

## 7. Under the hood: the sixth question

Every card and lesson answers: **How do I look inside it?** Always four layers, in this order:

| Layer | Question |
|---|---|
| 1. Its own objects | What did it write into the API, and what does its status say? |
| 2. Its own door | Does it have a CLI or debug port showing what it believes? |
| 3. Its data on the node | Where does it keep state, and can I read it? |
| 4. Its logs and metrics | What does it say about itself? |

For eBPF-backed tools (Cilium, Falco, Tetragon, Beyla), layer 3 shows **which programs and maps the tool loaded**, through
the tool's own CLI, and links to the nft/eBPF course. The page never explains what a program, map or verifier is.

Starting list, **from memory, none run yet**. Each command is run and quoted when its page is written, and corrected or
dropped if it does not behave:

| Tool | Layer 1 | Layer 2 | Layer 3 | Layer 4 |
|---|---|---|---|---|
| Cilium | `CiliumEndpoint`, `CiliumNetworkPolicy` | in-Pod CLI (`cilium-dbg status`, `endpoint list`, `service list`), `hubble observe` | BPF maps (`cilium-dbg bpf lb list`, `bpf ct list global`) | agent log, Hubble metrics |
| Istio ambient | `PeerAuthentication`, `AuthorizationPolicy` | `istioctl ztunnel-config workloads`, ztunnel admin port | which Pods are enrolled | `ztunnel` log, `istiod` metrics |
| Argo CD | Application `status` | `argocd app diff`, rendered manifests | cached repo in the repo-server | controller log, `argocd_app_info` |
| Kyverno | `PolicyReport` | `kyverno apply` and `test` | registered webhooks | admission-controller log |
| cert-manager, trust-manager | Certificate, Order, Bundle | `cmctl status certificate` | the Secret (`openssl x509 -text`) | controller log |
| External Secrets | `ExternalSecret`, `ClusterSecretStore` conditions | read the store directly | the owned Secret and refresh time | controller log |
| Keycloak | realm export | `/.well-known/openid-configuration`, admin REST | realm and database | events log |
| Prometheus | scrape config | `/targets`, `/rules`, `/api/v1/status/tsdb`, `promtool` | TSDB blocks and WAL | its `/metrics` |
| Loki, Tempo, Alloy | configs | `/ready`, `/status`, Alloy's debug UI | chunks, blocks, WAL | their `/metrics` |
| Falco, Tetragon, Beyla | rules, policies | `tetra`, Beyla `/metrics`, Falco rule listing | programs and maps loaded | debug-level log |
| WAF | rule set | audit log | rule files | access log |

## 8. Real output without a live capstone

| Tier | What | Used by |
|---|---|---|
| 0 | read recorded real output | maps, most cards, Istio ambient, Argo CD, cert-manager, ESO |
| 1 | one privileged container, or a few Docker containers (Act I-IV, X 08b, XI style) | WAF, Redis, gRPC, Keycloak, cosign, Prometheus, Alertmanager, Alloy, Loki, Tempo, `kyverno apply`, `promtool`, `openssl` |
| 2 | one kind node | A1, A2, B1, C3, C4 |
| never | the full platform | proven once by the capstone itself |

Recorded output comes from the gap log (50 real errors with symptoms), the platform review (live checks of 3 Nov), and the
capstone's own scripts. A bring-up of the capstone to capture more is the reader's call, not assumed.

## 9. What the big platforms recommend (Big Bang's docs, read 3 Nov)

| Tool | Recommendation | Page |
|---|---|---|
| Kyverno | An exception ladder: fix the resource; narrow name-based exclusion; namespace exclusion; limit the policy to some namespaces; add allowances; a PolicyException; disable last. Justify every exclusion in a comment; involve security. A PolicyException with a wrong `policyRefs` name **silently never applies** | C2 |
| Keycloak | Bundled database is development only; external database; set replicas; test **database and realm restores together**; replace the default admin, use a separate admin identity after bootstrap | C1 |
| ApplicationSet | Git-file generators for team self-service; `sourceNamespaces`; progressive syncs experimental (verify against official docs); a thundering herd from one controller across tenants (secondary sources, verify) | B2 |
| Prometheus | symptom-based alerts, few that page, consistent recording-rule names, small consoles | D1, D2 |
| Istio | each package documents its own mesh policy | A5 |

Everything else about Big Bang is **from memory, verify** until read.

## 10. Ready for the capstone: the gate

| Mechanism | What it is |
|---|---|
| Capstone map (page `A0`, extended) | every box in the capstone: tool, purpose, the page that taught it, where it is configured |
| "No unknown boxes" check | a script compares the platform's tool list with the course's tool list and fails if a tool has no page. Built when Part 2 is written |
| Milestone after each act | the reader reads the real capstone files for that spine in chat and says what each section does **before** seeing the answer |
| The gate | from a blank page: trace one request, one change, one refusal and one signal across the capstone; answer the six questions for three tools picked at random; solve three symptom drills from the gap log. Pass bar: no hop, object or file named wrongly |

The gate can be passed after the **Core** path.

## 11. Order of delivery

| Wave | Content | Why |
|---|---|---|
| 1 | Act XII Core (A0-A6) | the shop's first failure is "it does not load" |
| 2 | Act XIII Core (B0-B4) | next: "why is it OutOfSync" |
| 3 | Act XIV Core (C0-C5) | then: "why was I refused" |
| 4 | Act XV Core (D0-D4) | then: "what is it doing" |
| 5 | the gate, then Depth pages (A7-A8, B5-B6, D5, Act XVI) | judgement, after the reader can read the capstone |

Wave 1 pass plan is the Act XII Core table above; it needs the reader's approval before any page is written.

## 12. Risks and open decisions

- A card that cannot predict-first or break something is the wrong shape; it becomes a lesson.
- About 52 pages is large; Core (about 28) is the commitment, Depth is optional.
- Commands in section 7 are unverified; real runs may change the table.
- Argo CD ApplicationSet claims come from secondary sources: verify before B2.
- Recorded output is limited to the gap log and review until a bring-up is chosen.
- Open: the reader's approval of the Core path and of Wave 1. Defaults if not changed: keep Acts I-XI, append Part 2, teach
  ambient mesh, defer Rollouts, Chaos Mesh and OpenTofu out of Core, skip the CI tools.
