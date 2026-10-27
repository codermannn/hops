# site/ — the course as a website

[Astro](https://astro.build) + [Starlight](https://starlight.astro.build), with the Flexoki theme
and Mermaid. It builds the course in `../course/`, `../reference/`, `../exam-prep/` and a few pages
from `../docs/`.

## Commands

Run from this directory. `../setup.sh` installs everything first.

```bash
npm run dev            # sync, then serve at http://localhost:4321
npm run build          # sync, social cards, build to dist/ (fails on a broken link or anchor)
npm run preview        # serve dist/
npm run verify         # type-check + ESLint + Prettier (scripts and libraries)
npm run check:mermaid  # render every Mermaid block with mermaid-cli (uses Chrome)
npm run format         # fix Prettier issues
```

If `npm ci` fails with `EPERM … _cacache`, run `sudo chown -R $(id -u):$(id -g) ~/.npm` once.

## The one rule: Markdown is the source of truth

Edit lessons in `../course/`, never here. `scripts/sync-content.mjs` (modules in `scripts/sync/`)
projects the Markdown into `src/content/docs/` on every `dev` and `build`. That directory is
git-ignored except four hand-written pages: `index.mdx`, `progress.mdx`, `history-map.mdx`, `404.md`.
**The sync deletes anything else in it.** A page you write by hand must be listed in `HAND_WRITTEN`
in `scripts/sync/config.mjs`.

What the sync adds:

| It does | Why |
|---|---|
| `title` from the `# H1`, `description` from the first paragraph; removes the H1 | Starlight needs both and renders the title itself |
| Rewrites relative links (`01-the-fd-table.md` → `/act-1/the-fd-table/`) | The number moves to `sidebar.order`, so URLs survive renumbering |
| `sidebar.order` from the filename (`01b-` → 12) | Reading order without a hand-kept list |
| Wraps recurring blockquotes in `.callout--<kind>` (below) | Colour and an icon on the site; plain on GitHub |
| Tags a code fence `bash` only when every line is confidently a command | Output and diagrams stay uncoloured on purpose |
| `lastUpdated` from the source file's last commit date | Starlight cannot read git for generated files |
| Writes `src/lib/lesson-meta.generated.json` (minutes, command blocks, lab needed) | Feeds the lesson meter and the reading order |

A relative link with no page behind it is sent to GitHub, using the `origin` remote
(`SOURCE_REPO_URL` overrides it). Every run lists them; `node scripts/sync-content.mjs --strict`
exits non-zero if there are any. A document outside `../course/` gets a page only if it is listed in
`SINGLES` in `scripts/sync/config.mjs`.

## Adding things

**A lesson:** put the file in its act directory with a numeric prefix, then rerun. It gets a stack
rail only if you also add it to `LAYER_BY_PATH` in `src/lib/layers.ts` (a judgement call, never
automatic).

**An act:** touch all of these. The first two are guarded (the sync fails if they disagree); the last
three fail quietly.

| Where | What it gives the act |
|---|---|
| `src/data/acts.json` | the sidebar group, progress counts, "next act" card |
| `ACTS` in `scripts/sync/config.mjs` | the pages exist at all (same slugs, same order as `acts.json`) |
| `SECTIONS` in `src/lib/sections.ts` | the eyebrow, breadcrumb and "up" link |
| `MOTIFS` in `src/components/Motif.astro` | the drawn mark by each title (build crashes without it) |
| a card in `scripts/gen-og.mjs` and its id in `SECTION_CARDS` in `src/components/Head.astro` | the act's social preview |

## Callouts

| Source blockquote starts with | Renders as |
|---|---|
| `> **Predict first —**` | prediction box (the reader types a guess) |
| `> **Check yourself**` or `> **Question N**` | checkpoint with a reveal |
| `> **You understand this when you can**` | mastery checklist |
| `> **Ticket:**` | on-call drill |
| `> **On your own machine —**` | Mac-specific note |
| `> **Where:**` | where a command runs |
| `> **The file:**` | the kernel file that settles it |
| `> **Side road —**` | optional detour |

The blockquote is wrapped in a `<div>`, so its Markdown still renders and the source stays plain.

## Reader features

- **Progress** (`src/lib/progress.ts`): `localStorage` only, key `hops:progress:v1`, keyed on the
  page path. Until the reader ticks anything, every lesson up to `READ_THROUGH` counts as done. Review
  and prediction data use `hops:review:v1` and `hops:predictions:v1`; the last lesson visited uses
  `hops:last:v1`. Storage access is wrapped in `try/catch`, so the site works with storage blocked.
- **Order and counts** (`src/lib/course-order.ts`): lesson order, "Lesson n of m" and the next-act
  card all derive from the generated lesson meta.
- **Sidebar** (`src/components/Sidebar.astro`): accordion by act; ticks and "done/total" appear when
  JavaScript is on.
- **Reading bar:** CSS scroll-driven animation in `global.css`, shown only where supported and not
  under reduced motion.

## Theming

`starlight-theme-flexoki` owns colour and the type scale. `src/styles/tokens.css` adds the Aspekta
typeface, an 8px spacing grid, radii and motion; `src/styles/global.css` styles the course's own
components. The content column is 54rem wide, with prose held to `--kz-measure` (41rem) so code and
diagrams can use the full width. Expressive Code is left to the theme: do not pass it a single theme
or override `codeBackground`, because code blocks vanish in one of the two colour modes.

## Deploying

The output is static (`dist/`). For a subpath deploy, set both variables, because the sync reads
`BASE_PATH` too:

```bash
SITE_URL=https://you.github.io BASE_PATH=/hops npm run build
```

`SITE_URL` defaults to the placeholder `https://hops.pages.dev`.
