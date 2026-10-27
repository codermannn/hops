# Glossary

One word per concept.

| Term | Means |
|---|---|
| **act** | A numbered group of lessons, in `course/act-NN-…/`. |
| **lesson** | One numbered Markdown file in an act. Letter suffixes (`05b`) are variants that sit beside their parent. |
| **drill** | One `## Drill N` entry in an act's `diagnose.md`. |
| **route** | An ordering of the same lessons for a purpose (narrative, exam, platform). Defined in `data/routes.json`. |
| **path page** | The reader-facing page that presents a route as a step table. |
| **lab** | The container and cluster the lessons run against; its source is `course/code/`. |
| **capstone** | The closing multi-lesson build at the end of the course. |
| **harness** | `tools/harness`: the invariants checked on every change. |
| **baseline** | `tools/harness/baseline.tsv`: known overruns that may shrink but not grow. |
| **cheat sheet** | A one-screen page of commands grouped by task, in `reference/cheatsheets/`. |
