// sync-content — Per-page parsing, pagination, the code page and frontmatter.
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import path from 'node:path';
import { REPO, OUT, BASE, CODE_FILES, CODE_PAGE } from './config.mjs';
import { plainText, summarise, maskFences } from './text.mjs';
import { NAV_LINE_RE } from './markup.mjs';

// -- Page generation ----------------------------------------------------------

export function parsePage(raw, srcRel) {
  if (raw.includes('@@X')) throw new Error(`${srcRel}: source contains the reserved marker @@X`);

  const lines = raw.split('\n');
  let i = 0;
  while (i < lines.length && lines[i].trim() === '') i++;

  // `<!-- site:cut -->` ends the published page. journey-map.md is both the reader-facing map and the
  // authoring doc for whoever writes the next stage; the planning half (tool-selection reasoning, build
  // order, open questions) belongs in the repo but not in front of someone who came to see the
  // destination. The marker keeps one source of truth without publishing the backlog.
  const cutAt = lines.findIndex((l) => /^\s*<!--\s*site:cut\s*-->\s*$/i.test(l));
  if (cutAt !== -1) lines.length = cutAt;

  let title = null;
  if (lines[i]?.startsWith('# ')) {
    title = plainText(lines[i].slice(2));
    lines.splice(i, 1);
    while (lines[i]?.trim() === '') lines.splice(i, 1);
  }

  // Description: the first ordinary paragraph. Skip blockquote callouts, tables, lists, headings,
  // code and raw HTML — those are structure, not a summary. Inline code is fine; plainText strips
  // the backticks.
  let description = '';
  const [maskedForDesc] = maskFences(lines.join('\n'));
  // A folded answer is an ordinary paragraph as far as this scan is concerned, and on the
  // test-yourself pages it is the *first* one — so without this the page's own meta description
  // would give away question 1. Drop every `<details>` region before looking.
  const blocks = maskedForDesc
    .replace(/<details>[\s\S]*?<\/details>/gi, '')
    .split(/\n\s*\n/)
    .map((b) => b.trim())
    .filter(Boolean);
  for (const block of blocks) {
    if (/^([<>|#*!-]|\d+\.|@@X)/.test(block) || NAV_LINE_RE.test(block)) continue;
    description = summarise(plainText(block));
    break;
  }
  // A page that is nothing but questions and their folded answers (test-yourself) has no ordinary
  // paragraph at all, and falling through left it describing itself as "<details> <summary>Answer".
  // Its opening blockquote is the page's own instructions, which is exactly the summary we want.
  if (!description) {
    const quote = blocks.find((b) => b.startsWith('>'));
    if (quote) description = summarise(plainText(quote.replace(/^\s*>\s?/gm, '')));
  }

  return { title, description, body: lines.join('\n').trim() };
}

/**
 * Starlight's prev/next cards follow *sidebar order*, which is not always the authored reading path.
 * Act I is the clear case: its climax (`06-everything-is-a-file.md`) hands the reader straight to
 * `test-yourself.md`, but sidebar order puts the explicitly-optional `06b-the-container-filesystem.md`
 * next — so the site spliced a side-road into the main path and dropped the recall page the lesson's
 * own closing sentence was pointing at.
 *
 * The author already states the intended path, on the footer nav line that `tagLessonNav` strips. So
 * read it here, before it goes, and hand it to Starlight as explicit `prev`/`next` frontmatter. The
 * `↑` arm is ignored: linking up to the act overview is the page-title eyebrow's job.
 */
export function paginationFromNav(body, srcRel, urlMap) {
  const lines = body.split('\n');
  let last = lines.length - 1;
  while (last >= 0 && lines[last].trim() === '') last--;
  if (last < 0) return {};

  const line = lines[last].trim();
  if (!NAV_LINE_RE.test(line) || !line.includes('](')) return {};

  const srcDir = path.posix.dirname(srcRel);
  const found = {};
  for (const raw of line.split(/\s+·\s+/)) {
    const arm = raw.trim();
    let dir = null;
    if (arm.startsWith('←')) dir = 'prev';
    else if (/(?:^|\s)Next:/.test(arm) || arm.endsWith('→')) dir = 'next';
    if (!dir || found[dir]) continue;

    const m = arm.match(/\[([^\]]+)\]\(([^)\s#]+)(?:#[^)]*)?\)/);
    if (!m) continue;
    const url = urlMap.get(path.posix.normalize(path.posix.join(srcDir, m[2])));
    if (url) found[dir] = { link: url, label: plainText(m[1]) };
  }
  return found;
}

/**
 * A heading's anchor, matching `github-slugger` — which is what Starlight generates heading ids with.
 *
 * The one rule worth stating, because getting it wrong is silent: punctuation is *deleted*, hyphens are
 * *kept*. So `fd-demo.c` is `fd-democ`, not `fddemoc`. A near-miss here does not 404 — the link just
 * quietly lands at the top of the page instead of at the file, on every reference in Act I.
 */
export function slugify(heading) {
  return heading
    .toLowerCase()
    .replace(/[^a-z0-9 -]/g, '')
    .replace(/ +/g, '-');
}

/**
 * Build `/reference/the-code/` — every source file the course carries, in full.
 *
 * The opening section is the part that matters for a website-only reader: the lab image is built with
 * `docker build -t netlab course/code`, which needs a build *context*, so someone who
 * never clones cannot run that command. Copying four files into a directory is the whole workaround,
 * and it belongs next to the files being copied.
 *
 * Any link written here must be a finished site URL. This body is assembled directly and never passes
 * through `rewriteLinks`, so a relative `README.md` would resolve against `/reference/` and 404.
 */
export async function buildCodePage(lastUpdated) {
  const parts = [];

  parts.push(
    'Every file the course compiles, in full. The lessons quote fragments of these where a fragment is' +
      ' the point; this is the whole of it, so nothing in the course refers to code you cannot see.',
    '',
    '## Reading on the web? You need one folder, once',
    '',
    'The course asks you to clone it, but almost nothing actually depends on that. The lab image bakes' +
      ' these sources in at `/code`, and every command in Acts I–IV runs *inside* the container against' +
      ' that path — so the only step that ever names a folder on your Mac is the `docker build` that' +
      ' creates the image. Do that once from a folder you made yourself and you are done:',
    '',
    '```bash',
    'mkdir netlab && cd netlab',
    '# save all four files below into this folder, then:',
    'docker build -t netlab .',
    '```',
    '',
    '```bash',
    'ls               # minihttp.c  fd-demo.c  Makefile  Dockerfile',
    'docker images    # netlab      <- the only artefact that matters from here on',
    '```',
    '',
    '**After that, the folder has done its job.** The sources live inside the image, so no later lesson' +
      ' reads your filesystem: there is no working directory to be in and no path to keep track of. Keep' +
      ' the folder only if you want to *edit* the server later and mount your copy over `/code` — an' +
      ` optional detour described in [running the lab](${BASE}/reference/build-the-lab-image/), and not` +
      ' something any lesson asks for.',
    '',
    '### The three things worth knowing',
    '',
    '1. **Copy the `Makefile` with its tab intact.** `make` fails on spaces with the famously unhelpful' +
      ' *"missing separator"*. The copy button on the block below preserves it; a manual retype may not.',
    '2. **`docker build -t netlab .`** — the `.` is the folder holding the `Dockerfile`, which is why the' +
      ' course writes `course/code` instead when you have cloned. Same image either' +
      ' way. Wherever the course shows the cloned form — the orientation, Act I lesson 1 — the `.` form' +
      ' is shown beside it.',
    '3. **You never compile on macOS.** These are Linux programs reading Linux `/proc`. `cc` runs inside' +
      ' the container, against `/code`.',
    '',
    '> **On your own machine —** you *can* build minihttp natively (`cc -Wall -o minihttp minihttp.c &&' +
      ' ./minihttp 8080`) and curl it, because sockets are POSIX. What you cannot do is the rest of Act' +
      " I: `/proc/net/tcp`, `/proc/<pid>/fd` and the fd table simply don't exist on macOS. That absence" +
      ' is the reason the container is here at all — worth confirming yourself, since it makes the point' +
      ' better than being told.',
    '',
    '### Act V needs nothing from here',
    '',
    'Act V swaps the container for a real Kubernetes cluster built by `kind`. Its manifests come from one' +
      ' of two places, and neither is this repository: the cluster config, Deployments, Services and' +
      ' NetworkPolicies are written out by the lesson that needs them with a `cat > file <<EOF` you run' +
      ' wherever you are standing, and the three big third-party installs — Flannel, Calico and' +
      ' ingress-nginx — are `kubectl apply -f <upstream URL>`. So the folder above is an Acts I–IV' +
      ' concern only.',
    '',
  );

  for (const file of CODE_FILES) {
    const source = await readFile(path.join(REPO, file.src), 'utf8');
    parts.push(
      `## ${file.heading}`,
      '',
      file.blurb,
      '',
      '```' + file.lang,
      source.replace(/\n+$/, ''),
      '```',
      '',
    );
  }

  const body = parts.join('\n');
  const fm = frontmatter({
    title: 'The code, in full',
    description:
      'Every source file the course compiles — minihttp.c, fd-demo.c, the Makefile and the Dockerfile —' +
      ' with a way to build the lab image without cloning the repository.',
    order: CODE_PAGE.order,
    label: 'The source code',
    lastUpdated,
  });

  const out = path.join(OUT, CODE_PAGE.dest);
  await mkdir(path.dirname(out), { recursive: true });
  await writeFile(out, `${fm}${body}`);
}

export function frontmatter({ title, description, order, label, prev, next, lastUpdated }) {
  const out = ['---', `title: ${JSON.stringify(title)}`];
  if (description) out.push(`description: ${JSON.stringify(description)}`);
  // Always emitted, including as `false`: with the global option on, leaving it unset makes Starlight
  // fall back to `git log` on the generated file, which has no history and logs a warning per page.
  //
  // Unquoted, because Starlight's schema is `z.union([z.date(), z.boolean()])` and only a bare ISO 8601
  // scalar is parsed by YAML as a timestamp — quoting it yields a string and fails the union.
  out.push(`lastUpdated: ${lastUpdated === false ? 'false' : lastUpdated}`);
  out.push('sidebar:', `  order: ${order}`);
  if (label && label !== title) out.push(`  label: ${JSON.stringify(label)}`);
  for (const [key, arm] of [
    ['prev', prev],
    ['next', next],
  ]) {
    if (!arm) continue;
    out.push(
      `${key}:`,
      `  link: ${JSON.stringify(arm.link)}`,
      `  label: ${JSON.stringify(arm.label)}`,
    );
  }
  out.push('---', '');
  return out.join('\n');
}
