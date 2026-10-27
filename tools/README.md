# tools/ — generators and the harness

Standard-library Python only (3.11+). Run everything from this directory.

## Commands

```bash
python3 -m harness --strict           # every invariant, warnings fail too (what CI runs)
python3 -m harness                    # same, but only failures fail
python3 -m harness path/to/lesson.md  # one file (what the save hook runs)
python3 -m harness --list             # every rule and the reason it exists
python3 -m harness --graph            # what the tool graph and the curriculum cover
python3 -m harness --tighten-baseline # lock in improvements (the ratchet only goes down)
python3 -m harness --format sarif     # findings for GitHub code scanning
python3 -m unittest discover -s harness/tests -t harness/tests   # the harness's own tests
```

Exit codes: `0` clean, `1` a failing finding (or any finding under `--strict`), `2` bad usage.

| Script | Does |
|---|---|
| `gen_curriculum.py` | writes `docs/curriculum.md` from `data/curriculum.json` |
| `gen_reference.py [--check]` | writes `reference/tools/` and `reference/cheatsheets/` from `data/reference.json`, after checking every command against `data/capabilities.json` |
| `gen_route_tables.py` | rewrites the step tables on the route pages from `data/routes.json` |
| `gen_figures.py [--check\|--report\|--lesson P\|--gaps [N]]` | measures words, diagrams, snippets, outputs and ASCII pictures per lesson, act and route into `data/figures.json`; `--gaps` lists lessons with no diagram or picture |
| `remeasure.py [--write]` | measures the course's word counts and updates the published claims |
| `gen_command_tables.py` | builds the skeleton of `docs/notes/per-act-commands.md` from the commands each lesson runs |
| `new_lesson.py <act-dir> <number> "<Title>" <slug>` | scaffolds a lesson that passes the invariants by construction, and a stub line in `docs/lesson-index.md` |
| `probe_lab.py` | asks the `netlab` image which tools it has and writes `data/lab-inventory.json` |
| `check_pedagogy.py` | the harness under its old name, for existing callers |
| `pedagogy_hook.py` | the save hook (below) |

## How the harness works

- **Gates, not judgement.** Checks are deterministic facts: structure, order, budgets, links,
  the knowledge graph. Whether a lesson keeps the reader curious is read by a person.
- **Fail closed.** An invariant that raises is a failure (`harness.crash`); it never passes silently.
- **Ratchet.** `harness/baseline.tsv` records each older lesson's count per rule. An increase
  fails; a decrease asks you to run `--tighten-baseline`; a file with no line is allowed zero.
- **Exceptions** live in `harness/exceptions.py`, each with a reason; `exceptions.unused` reports
  any that no longer excuse anything.
- **Paths** are declared once in `harness/paths.py`. `HARNESS_ROOT=<dir>` points the whole harness
  at another root, which is how the tests run on a sandbox copy.
- **Budgets:** no harness module past 350 lines; no lesson past 10,000 words.

## The knowledge graph

`data/curriculum.json` records every concept and the lesson that introduces it, every planned
lesson (use case, at most five new words, what it needs) and every capstone phase. The
`curriculum.*` invariants check it: no prerequisite cycles; nothing is needed before it is
introduced; a lesson's *New words* introduce only concepts introduced there; a planned lesson leaves
the plan when its file exists; `docs/curriculum.md` matches the JSON. Coverage is partial by design.

## Adding an invariant

1. Write the check in `harness/invariants/<concern>.py`, returning `Finding`s that carry a path.
2. Register it in `harness/invariants/__init__.py` with a severity, a scope and a reason.
3. Add a test that makes it fire: a synthetic course in `tests/test_file_rules.py` for a per-file
   rule, or a mutation in `tests/test_repo_rules.py` for a repo-wide one.
4. If the course already violates it, run `--adopt-baseline` once and let the ratchet take it to zero.

## The save hook

`pedagogy_hook.py` is a Claude Code `PostToolUse` hook, wired in `.claude/settings.json` (a personal
file, not committed). When a course Markdown file is written it runs the harness on that file and, on
failure, prints the findings and exits 2 so the assistant sees them while still editing.
