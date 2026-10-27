# Repository structure

| Path | Kind | Edited by hand? | Notes |
|---|---|---|---|
| `course/` | authored | yes | Lesson source. Act directories are zero-padded (`act-01-…`) so listings sort. |
| `exam-prep/` | authored | yes | Companion study material; step tables are generated (see below). |
| `reference/` | mixed | partly | A standalone lookup section (no links into the lessons). Tool pages and cheat sheets are generated; the rest is by hand. |
| `data/` | authored data | yes | JSON sources of truth: curriculum, routes, capabilities, lab inventory. |
| `illustrations/` | authored + generator | yes | SVG sources and the generator in `_build/`. |
| `docs/` | authored | yes | Plans and working notes. |
| `tools/` | code | yes | Generators and the `harness` checks. Scripts are `snake_case.py`. |
| `site/` | code | yes | Static site. `src/content/docs/` is generated and git-ignored apart from `index.mdx`, `progress.mdx`, `history-map.mdx` and `404.md`. |

## Generated files

| Output | Generator | Source |
|---|---|---|
| `docs/curriculum.md` | `tools/gen_curriculum.py` | `data/curriculum.json` |
| `reference/tools/*.md`, `reference/cheatsheets/*.md` | `tools/gen_reference.py` | `data/reference.json`, checked against `data/capabilities.json` |
| word and drill counts in `exam-prep/the-exam-path.md`, `docs/the-platform-path.md` | `tools/gen_route_tables.py` | `data/routes.json` |
| claimed word totals | `tools/remeasure.py --write` | the course text |
| `site/src/content/docs/**` | `site/scripts/sync-content.mjs` | `course/`, `reference/`, `exam-prep/`, `docs/` |

CI runs every generator and fails if `git diff` is not empty afterwards. The site workflow also type-checks, lints, validates links and renders every Mermaid diagram (`npm run check:mermaid`).

## Dependency direction

`tools/` reads the content directories and `data/`; it imports nothing from `site/`.
`site/` reads the content directories; it imports nothing from `tools/`.
The content directories link to each other freely, and the harness checks that every link resolves.
