# Contributing

## 1. Set up (once)

```bash
./setup.sh          # macOS + Homebrew. Installs Node, Python, Docker, kind, kubectl, Chrome,
                    # the site's npm packages and the lab image, then verifies. Safe to repeat.
./setup.sh --check  # report only; installs nothing
```

Requirements it enforces: Node ≥ 22.23.4, Python ≥ 3.11 (standard library only), Docker running.

## 2. The rules

| Rule | Why |
|---|---|
| Edit lessons only in `course/`. Never edit `site/src/content/docs/` (generated, git-ignored). | The site is a projection of the Markdown. |
| Never hand-edit a generated file (table below). Edit its source and regenerate. | CI regenerates and fails on any diff. |
| Every shell block in a lesson starts with where it runs: `# [mac]`, `# [lab]`, `# [node: …]`, `# [pod: …]`. | The harness fails otherwise. |
| Every output quoted in a lesson comes from a real run. | The course teaches by evidence. |
| Do not commit `.claude/settings.json` or `kind-2node.yaml`. | Personal files, git-ignored. |

Working rules for the AI assistant are in [`CLAUDE.md`](CLAUDE.md).

## 3. Run the checks

Run exactly these, in this order, before opening a pull request. All must pass.

```bash
# 1. Regenerate everything derived from your edits
cd tools
python3 gen_curriculum.py
python3 gen_reference.py
python3 remeasure.py --write
python3 gen_route_tables.py

# 2. Course checks and their own tests
python3 -m harness --strict          # must print: every invariant holds
python3 -m unittest discover -s harness/tests -t harness/tests

# 3. Site
cd ../site
npm run build            # syncs, builds, and fails on a broken link or heading anchor
npm run verify           # type-check, ESLint, Prettier
npm run check:mermaid    # renders every Mermaid diagram (uses Chrome)
```

`python3 -m harness --tighten-baseline` (in `tools/`) locks in a lesson you made better.
Details of each tool: [`tools/README.md`](tools/README.md), [`site/README.md`](site/README.md).

## 4. What is generated

| File | Source | Command (in `tools/`) |
|---|---|---|
| `docs/curriculum.md` | `data/curriculum.json` | `python3 gen_curriculum.py` |
| `reference/tools/*.md`, `reference/cheatsheets/*.md` | `data/reference.json` | `python3 gen_reference.py` |
| Word counts in route pages and `journey-map.md` | the course text | `python3 remeasure.py --write` |
| Step tables in `exam-prep/the-exam-path.md`, `docs/the-platform-path.md` | `data/routes.json` | `python3 gen_route_tables.py` |

## 5. Commits and pull requests

- Prefixes: `feat:`, `fix:`, `docs:`, `refactor:`, `chore:`. One logical change per commit.
- CI runs only on pull requests and manual dispatch, never on a push to `main`.
- The pull request template lists the checks above.
