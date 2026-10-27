/**
 * progress.ts — client-side lesson progress.
 *
 * Keyed on `location.pathname` rather than Starlight's internal entry ids: those ids are an
 * implementation detail of the content loader and have changed shape between Starlight versions,
 * whereas the URL scheme is ours (`/act-1/the-fd-table/`) and is exactly what sync-content.mjs
 * already guarantees. Counting per act is then a prefix match.
 *
 * Everything is local to the browser — no accounts, no network. Clearing site data resets it to the
 * seed below.
 */
import lessonMeta from './lesson-meta.generated.json';

const KEY = 'hops:progress:v1';

/**
 * Where the reader had got to when the storage keys were reset. Until they tick or untick anything,
 * every lesson up to and including this one counts as done; the first write stores the real set and
 * this seed is never consulted again. The generated meta lists pages in reading order, so "up to"
 * is a prefix of its keys. Drills and recall pages are not seeded: they are something you do, not read.
 */
const READ_THROUGH = '/act-5/kube-proxy-limits/';
const SEEDED = /^\/(orientation|act-\d+)\//;
const NOT_SEEDED = /\/(diagnose|test-yourself)\/$/;

function seed(): Set<string> {
  const keys = Object.keys(lessonMeta);
  const end = keys.indexOf(READ_THROUGH);
  if (end < 0) return new Set();
  return new Set(keys.slice(0, end + 1).filter((k) => SEEDED.test(k) && !NOT_SEEDED.test(k)));
}

/** Trailing slash always present, so `/act-1/x` and `/act-1/x/` can't both be stored. */
export function normalise(path: string): string {
  const p = path.split('?')[0]!.split('#')[0]!;
  return p.endsWith('/') ? p : `${p}/`;
}

export function read(): Set<string> {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return seed();
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed)
      ? new Set(parsed.filter((v): v is string => typeof v === 'string'))
      : new Set();
  } catch {
    // Private-mode Safari and blocked-storage settings throw on access rather than returning null.
    return new Set();
  }
}

export function write(done: Set<string>): void {
  try {
    localStorage.setItem(KEY, JSON.stringify([...done]));
  } catch {
    /* storage unavailable — the toggle still works for this page view, it just won't persist */
  }
  document.dispatchEvent(new CustomEvent('ln:progress', { detail: { size: done.size } }));
}

export function isDone(path: string): boolean {
  return read().has(normalise(path));
}

export function setDone(path: string, value: boolean): void {
  const done = read();
  const key = normalise(path);
  if (value) done.add(key);
  else done.delete(key);
  write(done);
}

/** How many stored paths sit under `/<prefix>/`, including the act's own index page. */
export function countUnder(prefix: string): number {
  const p = normalise(prefix);
  let n = 0;
  for (const path of read()) if (path.startsWith(p)) n++;
  return n;
}

const LAST_KEY = 'hops:last:v1';

/** Remember the lesson the reader is on, so the home page can offer to go back to it. */
export function recordVisit(path: string): void {
  try {
    localStorage.setItem(LAST_KEY, normalise(path));
  } catch {
    /* storage unavailable — resume falls back to the first unfinished lesson */
  }
}

export function lastVisited(): string | null {
  try {
    return localStorage.getItem(LAST_KEY);
  } catch {
    return null;
  }
}

/** Pages done under `/<prefix>/`, not counting the act's own overview page. */
export function doneInAct(prefix: string): number {
  const p = normalise(prefix);
  let n = 0;
  for (const path of read()) if (path.startsWith(p) && path !== p) n++;
  return n;
}
