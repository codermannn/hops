# hops — working rules

A course that teaches networking from one process up to a Kubernetes platform, by building each
mechanism by hand before naming the tool. Course source: `course/`. Site (Astro
Starlight): `site/`. Checks: `tools/` (see `tools/README.md`). Reference pages: `reference/`. Data: `data/`. Architecture: `docs/architecture/`.

## Where the current state lives

| What | File |
|---|---|
| The syllabus, what is built, the order of work | `docs/journey-map.md` |
| What is taught where; planned lessons and capstone phases | `data/curriculum.json` (rendered as `docs/curriculum.md`) |
| How the reader learns (general patterns only), and the figure checks to run before sending | `docs/learning-preferences.md` |
| Every size figure (words, diagrams, snippets, outputs, drills): per lesson, act and route. Generated, never typed | `data/figures.json` |
| Plan for debugging a locked-down Pod and the service mesh (Act X) | `docs/debug-and-mesh-plan.md` |
| Plan for one identity across a traced request, and observing encrypted traffic (Acts XI, XII) | `docs/observability-identity-plan.md` |
| Plan for the standalone nft course (firewall, NAT, proxy, Kubernetes) | `docs/nftables-plan.md` |
| The capstone: the org, its repos, enforcement, phases, the board | `docs/capstone-plan.md` |
| The capstone, card by card: stages, primers, one-sitting cards | `docs/capstone-route.md` |
| How Claude builds the capstone locally as a reference, logs course gaps and turns them into tickets | `docs/capstone-build-plan.md` |
| The gaps the reference build finds in the course, one entry each, with real errors | `docs/capstone-gaps.md` |

Keep these current instead of keeping notes elsewhere.

## The reader

The primary reader is relearning the course and works **only in this chat**: they never open the
repo. They are new to Kubernetes and have not read Act IV 05–07, so never assume what only those
lessons teach. When they are lost, answer with short plain steps, a small table or diagram, and real
output from the cluster.

**When the reader is confused, or before writing anything they will read, read
`docs/learning-preferences.md`** and check the explanation against each pattern before sending.
It is a log of *how* they learn, with no topics, lesson names or quotes. Add a pattern only when a
confusion shows a new way of learning or sharpens one, and keep each to a few lines.

## Order of work: the reader leads

Each act is rebuilt when the reader reaches it, not before. For each act: the reader reads it →
confusions are checked against `docs/learning-preferences.md` → a pass plan (from it, with that act's planned lessons and use cases)
is approved before any lesson edit → rebuild → run the `lesson-reviewer` agent (`.claude/agents/`) on
what changed and fix what it finds → the reader rereads what changed → commit when told.
Small refinements on the way are expected.

## The lesson shape

As in `docs/journey-map.md` ("Building this path"); the harness enforces the structural half:

- the **use case is the wall**: a situation someone at work would hit, not a lab setup
- then by hand → *Predict first* → look → the cluster's way → tear down → *Check yourself* →
  *You understand this when…* → **New words** (at most five) → **Where you are now**
- one idea per lesson, about 1,500–2,000 words of prose; split rather than grow
- every shell block starts with where it runs: `# [mac]`, `# [lab]`, `# [node: …]`, `# [pod: …]`
- every acronym is spelled out, `Name (ACR)`, in its lesson or an earlier one (`terms.undefined-acronym`;
  older lessons are frozen in `baseline.tsv` and only improve)
- tables of at most four short columns
- every output quoted from a real run
- the use case beats the story: when the real-world case does not fit the running example, use the
  real one

## After editing course content

```bash
# [mac]
cd tools
python3 gen_figures.py --lesson <path-under-course>   # before editing: words, diagrams, snippets vs the act
python3 gen_curriculum.py && python3 remeasure.py --write && python3 gen_route_tables.py && python3 gen_figures.py
python3 -m harness --tighten-baseline     # if a lesson got better
python3 -m harness --strict               # must print "every invariant holds"
python3 -m unittest discover -s harness/tests -t harness/tests   # after changing tools/
```

When a planned lesson is written: remove it from `planned` in `data/curriculum.json` (its
concepts keep their `introduced`), and add the act's other concepts to the graph during its rebuild.

## The lab

- kind cluster `netlab`: `export KUBECONFIG=$HOME/.kube/kind/config`, then
  `command kubectl --context kind-netlab …`. Nodes: `docker exec netlab-control-plane|netlab-worker …`.
- No pseudo-terminal: instead of `kubectl … -it`, start with `-- sleep 3600` and send commands with
  `kubectl exec`.
- Kill processes by PID only, never a broad `pkill`. Delete everything you create in the cluster and
  confirm only `service/kubernetes` is left in `default`.
- Site: node is `/Users/lohiarahul/.nvm/versions/node/v24.21.0/bin/node` (the shell's `node`/`npm` are
  lazy-loading functions). Sync: `$NODE scripts/sync-content.mjs`; build:
  `$NODE node_modules/astro/bin/astro.mjs build`, both in `site/`.
- zsh: `noclobber` is set (overwrite with `>|`); `k` is an alias; unquoted variables do not split into
  words (use arrays); quote strings starting with `=`.

## Never

- Commit without the user saying so, each time.
- Commit `.claude/settings.json` or `kind-2node.yaml` (the user's own local files) or edit permission
  settings.
- Edit lessons in a pass before its plan is approved.
- Secrets: in this environment use 1Password or environment variables, never HashiCorp Vault.
