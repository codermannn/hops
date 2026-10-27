#!/usr/bin/env node
/**
 * sync-content.mjs — project the course Markdown into Starlight content.
 *
 * The lessons in `course/` stay the single source of truth: they are still plain
 * Markdown, still checked by `tools/check_pedagogy.py`, still readable on GitHub. This script is a
 * one-way projection of those files into `src/content/docs/`, adding only what Starlight needs:
 *
 *   1. Frontmatter (title from the H1, description from the opening paragraph, sidebar order/label).
 *   2. The H1 removed from the body — Starlight renders `title` as the page's <h1>, so leaving the
 *      original in place would print it twice.
 *   3. Relative `.md` links rewritten to site URLs (`01-the-fd-table.md` -> `/act-1/the-fd-table/`).
 *
 * Everything else — Mermaid fences, <details> answer reveals, the `> **Predict first —**` callouts,
 * code blocks — passes through untouched. Nothing in this script writes to the source files.
 *
 * Run `npm run sync`; `npm run dev` and `npm run build` do it for you.
 */
import { readFile, writeFile, mkdir, rm, readdir } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import path from 'node:path';
import {
  HERE,
  REPO,
  COURSE_DIR,
  OUT,
  BASE,
  SOURCE_REPO_URL,
  lastUpdatedFor,
  HAND_WRITTEN,
  CODE_FILES,
  CODE_PAGE,
  LABEL_OVERRIDES,
} from './sync/config.mjs';
import { numberedLabel, labelFromTitle } from './sync/text.mjs';
import { buildRoutes, rewriteLinks } from './sync/routes.mjs';
import {
  tagCodeFences,
  tagCallouts,
  tagAnswers,
  tagLessonNav,
  tagFigures,
  meterLesson,
} from './sync/markup.mjs';
import {
  parsePage,
  paginationFromNav,
  slugify,
  buildCodePage,
  frontmatter,
} from './sync/pages.mjs';

// -- Main ---------------------------------------------------------------------

async function main() {
  const routes = await buildRoutes();

  const urlMap = new Map(routes.map((r) => [r.src, r.url]));
  // The repo README links at the course folder itself rather than a file inside it.
  urlMap.set(COURSE_DIR, urlMap.get(`${COURSE_DIR}/README.md`));

  /* The .c/Makefile/Dockerfile sources are not pages, but lessons link to them — and on the site those
     links have somewhere real to go now. Each resolves to its own heading on the generated code page, so
     `[code/minihttp.c](../code/minihttp.c)` opens the actual file on GitHub and the right section of
     /reference/the-code/ on the web. Anchors match github-slugger, which is what Starlight uses. */
  const codeUrl = `${BASE}/${CODE_PAGE.dest.replace(/\.md$/, '')}/`;
  for (const file of CODE_FILES) {
    urlMap.set(file.src, `${codeUrl}#${slugify(file.heading)}`);
  }
  urlMap.set(`${COURSE_DIR}/code`, codeUrl);

  // Clear previously generated pages, but never the hand-written ones.
  if (existsSync(OUT)) {
    for (const entry of await readdir(OUT, { withFileTypes: true })) {
      if (HAND_WRITTEN.has(entry.name)) continue;
      await rm(path.join(OUT, entry.name), { recursive: true, force: true });
    }
  }

  // Which top-level sections have an overview page — i.e. whose page-title eyebrow can carry the
  // "up" link, which is what lets the footer nav block be dropped. Derived from the routes rather
  // than listed, so adding or removing a section README doesn't leave this behind.
  const sectionsWithOverview = new Set(
    routes.filter((r) => path.basename(r.dest) === 'index.md').map((r) => r.dest.split('/')[0]),
  );

  const unresolved = [];
  const meta = {};
  for (const r of routes) {
    const raw = await readFile(path.join(REPO, r.src), 'utf8');
    const { title, description, body } = parsePage(raw, r.src);
    if (!title) throw new Error(`${r.src}: no H1 to use as the page title`);

    const label = numberedLabel(
      r.number,
      LABEL_OVERRIDES[r.src] ?? r.label ?? labelFromTitle(title),
    );
    const content = tagLessonNav(
      tagFigures(
        tagAnswers(tagCallouts(tagCodeFences(rewriteLinks(body, r.src, urlMap, unresolved)))),
        r.src,
      ),
      r.dest,
      sectionsWithOverview,
    );
    const pagination = paginationFromNav(body, r.src, urlMap);
    const out = `${frontmatter({
      title,
      description,
      order: r.order,
      label,
      lastUpdated: lastUpdatedFor(r.src),
      ...pagination,
    })}${content}\n`;
    meta[r.url] = meterLesson(content);

    const dest = path.join(OUT, r.dest);
    await mkdir(path.dirname(dest), { recursive: true });
    await writeFile(dest, out, 'utf8');
  }

  /* Dated by the most recently touched source file on it, so the page's "last updated" tracks the code
     it displays rather than the script that assembles it. */
  const codeDates = CODE_FILES.map((f) => lastUpdatedFor(f.src))
    .filter(Boolean)
    .sort();
  await buildCodePage(codeDates.length ? codeDates[codeDates.length - 1] : false);

  // A generated module rather than frontmatter: adding fields to frontmatter would mean extending
  // Starlight's content schema, and these are derived values, not something an author sets.
  await writeFile(
    path.resolve(HERE, '../src/lib/lesson-meta.generated.json'),
    `${JSON.stringify(meta, null, 2)}\n`,
    'utf8',
  );

  console.log(`sync: wrote ${routes.length + 1} pages to src/content/docs/`);

  if (unresolved.length) {
    const shown = new Set();
    const dest = SOURCE_REPO_URL ? `sent to ${SOURCE_REPO_URL}/blob/main/` : 'LEFT DEAD';
    console.warn(`sync: ${unresolved.length} link(s) point outside the site, ${dest}:`);
    for (const u of unresolved) {
      const key = `${u.from} -> ${u.target}`;
      if (shown.has(key)) continue;
      shown.add(key);
      console.warn(`  ${key}`);
    }
    if (!SOURCE_REPO_URL) {
      console.warn(
        '  No GitHub `origin` remote to fall back to: these ship as relative .md hrefs that 404.',
      );
      console.warn(
        '  Set SOURCE_REPO_URL=https://github.com/<you>/hops to point them somewhere real.',
      );
    }
    if (process.argv.includes('--strict')) process.exit(1);
  }
}

main().catch((err) => {
  console.error(`sync failed: ${err.message}`);
  process.exit(1);
});
