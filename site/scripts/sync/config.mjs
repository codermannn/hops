// sync-content — Paths, the route table inputs, and everything derived from the repository.
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

export const HERE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'); // site/scripts
export const REPO = path.resolve(HERE, '../..');
export const COURSE_DIR = 'course';
export const OUT = path.resolve(HERE, '../src/content/docs');

/** Base path when the site is served from a subdirectory (e.g. a GitHub Pages project site). */
export const BASE = (process.env.BASE_PATH ?? '').replace(/\/+$/, '');
/**
 * Where a link that has no on-site page should point instead.
 *
 * Some links point at real files in the repository that are deliberately *not* pages (data files,
 * scripts). Left alone, they would reach the built HTML as a relative path the web server does not
 * have, a 404 that looks like a working link until it is clicked. They are pointed at the repository
 * instead, using `origin`.
 *
 * Deriving it from `origin` fixes that without asking whoever builds the site to know a flag, and it
 * stays correct in a fork, where a hardcoded URL would silently send every reader to someone else's
 * repository. An explicit SOURCE_REPO_URL still wins. Outside a git checkout, or with a non-GitHub
 * remote, the value is empty and those links are left exactly as they were — the previous behaviour.
 */
export function sourceRepoUrl() {
  const fromEnv = (process.env.SOURCE_REPO_URL ?? '').replace(/\/+$/, '');
  if (fromEnv) return fromEnv;
  let remote;
  try {
    remote = execFileSync('git', ['remote', 'get-url', 'origin'], {
      cwd: REPO,
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'ignore'],
    }).trim();
  } catch {
    return '';
  }
  // git@github.com:owner/repo.git and https://github.com/owner/repo(.git) both land on the same URL.
  const m = remote.match(
    /^(?:git@github\.com:|https?:\/\/(?:[^@/]*@)?github\.com\/)(.+?)(?:\.git)?$/,
  );
  return m ? `https://github.com/${m[1]}` : '';
}

export const SOURCE_REPO_URL = sourceRepoUrl();

/**
 * When each source file was last committed, so every page can say when it was last true.
 *
 * A course this close to kernel behaviour invites exactly one question — "is this still current?" —
 * and nothing on the site answered it. Starlight's own `lastUpdated` cannot: it runs `git log` against
 * the *rendered* file, and everything in src/content/docs is generated and gitignored, so it would
 * find no history at all. The date has to be carried over from the source file here.
 *
 * One `git log` for the whole repo rather than one per file (70 process spawns for data that arrives in
 * a single pass). Output is newest-first, so the first time a path appears is its last change.
 *
 * Returns an empty map outside a git checkout — a tarball download still builds, it just has no dates.
 */
export function lastCommitDates() {
  const dates = new Map();
  let out;
  try {
    out = execFileSync('git', ['log', '--pretty=format:@%cI', '--name-only', '--diff-filter=AMR'], {
      cwd: REPO,
      encoding: 'utf8',
      maxBuffer: 64 * 1024 * 1024,
      stdio: ['ignore', 'pipe', 'ignore'],
    });
  } catch {
    return dates;
  }

  let current = null;
  for (const line of out.split('\n')) {
    if (line.startsWith('@')) current = line.slice(1);
    else if (line && current && !dates.has(line)) dates.set(line, current);
  }
  return dates;
}

export const COMMIT_DATES = lastCommitDates();

/**
 * The `lastUpdated` value for a page, given its source path relative to the repo root.
 *
 * `false` — not a fallback to "now" — when a file has never been committed. A build timestamp on an
 * uncommitted draft would claim freshness the content has not earned, which is the opposite of what
 * this signal is for; Starlight omits the line entirely instead.
 */
export function lastUpdatedFor(srcRel) {
  return COMMIT_DATES.get(srcRel) ?? false;
}

// -- Route table ---------------------------------------------------------------
// Acts keep their reading order; the URL drops the numeric filename prefix (which lives on in
// `sidebar.order` instead) so links stay readable and survive a lesson being renumbered.
export const ACTS = [
  { srcDir: '00-orientation', slug: 'orientation' },
  { srcDir: 'act-01-one-machine', slug: 'act-1' },
  { srcDir: 'act-02-two-machines', slug: 'act-2' },
  { srcDir: 'act-03-the-internet', slug: 'act-3' },
  { srcDir: 'act-04-one-pretends-many', slug: 'act-4' },
  { srcDir: 'act-05-kubernetes', slug: 'act-5' },
  { srcDir: 'act-06-control-plane', slug: 'act-6' },
  { srcDir: 'act-07-workloads', slug: 'act-7' },
  { srcDir: 'act-08-trust', slug: 'act-8' },
  { srcDir: 'act-09-identity', slug: 'act-9' },
  { srcDir: 'act-10-cluster-security', slug: 'act-10' },
  { srcDir: 'act-11-observability', slug: 'act-11' },
  { srcDir: 'act-12-ebpf', slug: 'act-12' },
];

// The sidebar, eyebrows and progress page read `src/data/acts.json`; the sync reads the list above.
// Fail here, at sync time, if they disagree: that is how an act once went missing from the sidebar.
{
  const listed = JSON.parse(
    readFileSync(new URL('../../src/data/acts.json', import.meta.url), 'utf8'),
  ).map((a) => a.slug);
  const synced = ACTS.map((a) => a.slug);
  if (listed.join() !== synced.join()) {
    throw new Error(`src/data/acts.json (${listed}) and ACTS in config.mjs (${synced}) differ`);
  }
}

/**
 * Pages authored directly in src/content/docs rather than projected from the course Markdown.
 * The sync clears everything else in that directory, so anything hand-written must be listed here
 * or it will be deleted on the next run. These are also the only entries tracked by git.
 */
export const HAND_WRITTEN = new Set(['index.mdx', 'progress.mdx', 'history-map.mdx', '404.md']);

/** Standalone pages: [source relative to repo root, destination relative to docs root, order]. */
export const SINGLES = [
  [`${COURSE_DIR}/README.md`, 'course.md', 1],
  // Route C — same treatment as Route B's `exam-prep/the-exam-path.md` below: a route page is a
  // reader-facing document, unlike journey-map.md (Route A), which stays repo-only by design (see
  // the note further down). It sits in "Start here" rather than its own section because, unlike
  // exam-prep, it is one page with no sub-pages of its own.
  ['docs/the-platform-path.md', 'the-platform-path.md', 4],
  [`${COURSE_DIR}/the-whole-stack.md`, 'capstone/the-whole-stack.md', 1],
  [`${COURSE_DIR}/your-own-machine.md`, 'capstone/your-own-machine.md', 2],
  // The reference stands alone: it links to nothing in the lessons. Its hand-written pages are listed
  // here; the tool pages, cheat sheets and per-interface notes are whole directories (see
  // REFERENCE_DIRS in routes.mjs) because tools/gen_reference.py writes them.
  ['reference/index.md', 'reference/index.md', 1],
  ['reference/symptoms.md', 'reference/symptoms.md', 2],
  ['reference/tables.md', 'reference/tables.md', 5],
  ['reference/glossary.md', 'reference/glossary.md', 6],
  ['reference/where-it-lives.md', 'reference/where-it-lives.md', 7],
  ['reference/how-tools-work.md', 'reference/how-tools-work.md', 8],
  ['reference/macos.md', 'reference/macos.md', 9],
  ['reference/linux-host.md', 'reference/linux-host.md', 10],
  // Generated from data/curriculum.json by tools/gen_curriculum.py: what is taught where.
  ['docs/curriculum.md', 'curriculum.md', 5],
  // The lab image the lessons run in, next to the capstone that uses it.
  [`${COURSE_DIR}/code/README.md`, 'capstone/build-the-lab-image.md', 3],
  // exam-prep is deliberately NOT a course act — it is rehearsal for a timed exam, which is the
  // banking the course refuses to do. It publishes under its own section so a reader can find it
  // without it ever appearing beside the lessons.
  ['exam-prep/README.md', 'exam-prep/index.md', 1],
  ['exam-prep/the-exam-path.md', 'exam-prep/the-exam-path.md', 2],
  ['exam-prep/cka-domain-map.md', 'exam-prep/cka-domain-map.md', 3],
  ['exam-prep/cks-domain-map.md', 'exam-prep/cks-domain-map.md', 4],
  ['exam-prep/kubectl-speed.md', 'exam-prep/kubectl-speed.md', 5],
  ['exam-prep/exam-day.md', 'exam-prep/exam-day.md', 6],
  ['exam-prep/authoring-sprint.md', 'exam-prep/authoring-sprint.md', 7],
];

/**
 * The four source files, projected verbatim onto one page at `/capstone/the-code/`.
 *
 * This page exists because the course has two audiences and only one of them has the repo. The lessons
 * say things like "read `code/minihttp.c`" and show a *stripped* version of the server — fine if you
 * cloned, useless if you are reading the website, where the real file appeared nowhere at all. The
 * stripped version is also not the interesting one: minihttp.c's comments explain why every call is
 * there, which is a third of what Act I teaches.
 *
 * Generated rather than hand-written, for the same reason every lesson is: `course/code`
 * stays the single source of truth, and a page copied by hand would drift the first time the server
 * gains a line. `lang` is what Shiki highlights the fence as.
 *
 * `minihttp.static` is deliberately absent — it is a checked-in aarch64 binary, not something to read.
 */
export const CODE_FILES = [
  {
    src: `${COURSE_DIR}/code/minihttp.c`,
    lang: 'c',
    heading: 'minihttp.c',
    blurb:
      'The spine of the whole course: the ~40-line HTTP server you inspect in Act I, capture in Act III, ' +
      'run inside a namespace in Act IV and containerise in Act V. The comments are part of the lesson — ' +
      'they say why each call is there, not what it is called.',
  },
  {
    src: `${COURSE_DIR}/code/fd-demo.c`,
    lang: 'c',
    heading: 'fd-demo.c',
    blurb:
      'Opens a regular file and then a socket, and prints the descriptor it got for each. The whole point ' +
      'is the two numbers it prints, and that nothing in the program treats them differently.',
  },
  {
    src: `${COURSE_DIR}/code/Makefile`,
    lang: 'makefile',
    heading: 'Makefile',
    blurb: 'Builds both programs. Run inside the container — these are Linux binaries.',
  },
  {
    src: `${COURSE_DIR}/code/Dockerfile`,
    lang: 'dockerfile',
    heading: 'Dockerfile',
    blurb:
      "Builds `netlab`: netshoot's whole toolbox plus a C compiler, a real `lsof`, and `eza`. Its " +
      '`COPY . /code` is why building it needs the four files next to it in a directory.',
  },
];

/** Where `reference/the-code.md` is written, and the order it takes in the Reference sidebar. */
export const CODE_PAGE = { dest: 'capstone/the-code.md', order: 4 };

/** Supporting pages sort after the numbered lessons, in the order each act's README recommends. */
export const SUPPORTING_ORDER = {
  'levels.md': 880,
  'kind-on-a-vm.md': 5,
  'kinds.md': 890,
  'test-yourself.md': 900,
  'diagnose.md': 910,
};

export const SUPPORTING_LABELS = {
  'levels.md': 'What you can see, and from where',
  'kind-on-a-vm.md': 'Set up kind in an Ubuntu VM',
  'kinds.md': 'Every built-in kind',
  'test-yourself.md': 'Test yourself',
  'diagnose.md': 'Diagnose it',
};

/**
 * Sidebar labels where the authored H1 is a full sentence. Lesson titles are otherwise left exactly
 * as written — several are deliberately posed as a question rather than naming their answer, which is
 * the course's pedagogy, not an oversight to "fix".
 */
export const LABEL_OVERRIDES = {
  [`${COURSE_DIR}/README.md`]: 'The reading path',
  // Its H1 is "The code, and running the lab on macOS", which was fine when it was the only page about
  // the code. Now that the sources themselves have a page, two sidebar rows both began "The code" — so
  // this one is labelled by the job it actually does.
  [`${COURSE_DIR}/code/README.md`]: 'Running the lab',
  [`${COURSE_DIR}/act-01-one-machine/05b-tcp-states-and-the-syn-scan.md`]:
    'TCP states & the SYN scan',
  [`${COURSE_DIR}/act-01-one-machine/06b-the-container-filesystem.md`]:
    "The container's filesystem",
  [`${COURSE_DIR}/act-05-kubernetes/06b-gateway-api.md`]: 'Gateway API',
};
