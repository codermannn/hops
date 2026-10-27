// sync-content — The route table, the source -> URL map, and relative-link rewriting.
import { readdir } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import path from 'node:path';
import {
  REPO,
  COURSE_DIR,
  BASE,
  SOURCE_REPO_URL,
  ACTS,
  SINGLES,
  CODE_PAGE,
  SUPPORTING_LABELS,
} from './config.mjs';
import {
  orderFromFilename,
  slugFromFilename,
  lessonNumberFromFilename,
  maskCode,
  unmask,
} from './text.mjs';

// -- Build the route table and the source -> URL map ---------------------------

/**
 * Reference directories projected whole. `tools/` and `cheatsheets/` are written by
 * `tools/gen_reference.py` and must never be hand-edited; `under-the-hood/` is hand-written. All
 * three are listed as directories because their page lists change whenever `data/reference.json`
 * does, and an explicit list would be a second place to forget.
 */
export const REFERENCE_DIRS = [
  { srcDir: 'reference/tools', slug: 'reference/tools', order: 2 },
  { srcDir: 'reference/cheatsheets', slug: 'reference/cheatsheets', order: 2 },
  { srcDir: 'reference/under-the-hood', slug: 'reference/under-the-hood', order: 2 },
];

export async function buildRoutes() {
  const routes = SINGLES.map(([src, dest, order]) => ({ src, dest, order, handOrdered: true }));

  for (const wing of REFERENCE_DIRS) {
    const dir = path.join(REPO, wing.srcDir);
    if (!existsSync(dir)) continue;
    for (const rel of (await readdir(dir, { recursive: true })).sort()) {
      if (!rel.endsWith('.md')) continue;
      routes.push({
        src: `${wing.srcDir}/${rel}`,
        dest: `${wing.slug}/${rel}`,
        // A directory's index.md leads its group; everything else is alphabetical, because there is
        // no reading order inside a roster. You arrive at `conntrack` because you typed it.
        order: rel === 'index.md' ? 0 : wing.order,
      });
    }
  }

  for (const act of ACTS) {
    const dir = path.join(REPO, COURSE_DIR, act.srcDir);
    const files = (await readdir(dir)).filter((f) => f.endsWith('.md')).sort();
    for (const name of files) {
      routes.push({
        src: `${COURSE_DIR}/${act.srcDir}/${name}`,
        dest:
          name === 'README.md'
            ? `${act.slug}/index.md`
            : `${act.slug}/${slugFromFilename(name)}.md`,
        order: orderFromFilename(name),
        number: lessonNumberFromFilename(name),
        // Inside an "Act I — ..." sidebar group, repeating the act's own long title is noise.
        label:
          name === 'README.md' && act.slug.startsWith('act-')
            ? 'Overview'
            : SUPPORTING_LABELS[name],
      });
    }
  }

  for (const r of routes) {
    if (!existsSync(path.join(REPO, r.src))) throw new Error(`route source missing: ${r.src}`);
    const clean = r.dest.replace(/\.md$/, '').replace(/(^|\/)index$/, '$1');
    r.url = `${BASE}/${clean}`.replace(/([^/])$/, '$1/');
  }

  const seen = new Map();
  for (const r of routes) {
    if (seen.has(r.url))
      throw new Error(`URL collision at ${r.url}: ${seen.get(r.url)} + ${r.src}`);
    seen.set(r.url, r.src);
  }

  // Two pages in the same sidebar group claiming the same `order` do not error — Starlight silently
  // breaks the tie alphabetically, which is how `reference/the-code.md` and the drill index both sat
  // at 9 and happened to come out in the intended order by luck. Adding a page above either of them
  // would have reshuffled the group with nothing to say why. So: hand-written orders must be unique
  // within their group.
  //
  // Only `handOrdered` routes are checked. The eighty generated tool pages deliberately *share* one
  // order per group — there is no reading order inside a tool roster, and alphabetical is the point —
  // so a blanket check would fire on the one case where a tie is correct. CODE_PAGE is included by
  // adding its slot below, because it is hand-written even though it is assembled elsewhere.
  const slots = new Map([[`capstone:${CODE_PAGE.order}`, CODE_PAGE.dest]]);
  for (const r of routes) {
    if (!r.handOrdered) continue;
    const key = `${path.posix.dirname(r.dest)}:${r.order}`;
    if (slots.has(key)) {
      throw new Error(
        `sidebar order ${r.order} claimed twice in ${path.posix.dirname(r.dest)}: ${slots.get(key)} + ${r.dest}`,
      );
    }
    slots.set(key, r.dest);
  }

  return routes;
}

// -- Link rewriting ------------------------------------------------------------

export function rewriteLinks(body, srcRel, urlMap, unresolved) {
  const [masked, stash] = maskCode(body);
  const srcDir = path.posix.dirname(srcRel);

  const rewritten = masked.replace(/\]\(([^)\s]+)\)/g, (whole, target) => {
    if (/^(https?:|mailto:|#|\/)/.test(target)) return whole;

    const hashAt = target.indexOf('#');
    const hash = hashAt === -1 ? '' : target.slice(hashAt);
    const filePart = hashAt === -1 ? target : target.slice(0, hashAt);
    if (!filePart) return whole; // same-page anchor

    const resolved = path.posix.normalize(path.posix.join(srcDir, filePart)).replace(/\/$/, '');

    // Illustrations are referenced *relatively* by the lessons (`../../illustrations/…`) so the image
    // still renders when the Markdown is read on GitHub. scripts/sync-illustrations.mjs copies the
    // same files into public/, so on the site that path becomes an absolute URL under BASE. Without
    // this the relative path would fall through to `unresolved` and 404 on every lesson page.
    if (resolved.startsWith('illustrations/')) return `](${BASE}/${resolved}${hash})`;

    const url = urlMap.get(resolved);
    if (url) return `](${url}${hash})`;

    unresolved.push({ from: srcRel, target });
    if (SOURCE_REPO_URL) return `](${SOURCE_REPO_URL}/blob/main/${resolved}${hash})`;
    return whole;
  });

  return unmask(rewritten, stash);
}
