// sync-content — Filename ordering, label and summary helpers, and fence/code masking.
import { SUPPORTING_ORDER } from './config.mjs';

// -- Helpers -------------------------------------------------------------------

/** `01-foo.md` -> 10, `01b-foo.md` -> 12, `09-foo.md` -> 90. Keeps b/c variants beside their parent. */
export function orderFromFilename(name) {
  if (name === 'README.md') return -1; // below 0, so a `00-` lesson still sorts after the Overview
  if (name in SUPPORTING_ORDER) return SUPPORTING_ORDER[name];
  const m = name.match(/^(\d+)([a-z])?-/);
  if (!m) return 500;
  return Number(m[1]) * 10 + (m[2] ? m[2].charCodeAt(0) - 96 : 0);
}

/** `05b-tcp-states-and-the-syn-scan.md` -> `tcp-states-and-the-syn-scan`. */
export function slugFromFilename(name) {
  return name.replace(/\.md$/, '').replace(/^\d+[a-z]?-/, '');
}

/**
 * `02-veth-and-bridge.md` -> `02`; `01b-cgroups.md` -> `01b`; `README.md` and the supporting pages
 * -> null, because they are not lessons and have no number to carry.
 *
 * The lessons cite each other by this number several hundred times ("lesson 02's experiment"), and
 * the number is *not* the page's position in the sidebar: an act's Overview takes the first row, and
 * every lettered sub-lesson takes a row of its own, so `02-` is Act IV's fourth link. Prefixing the
 * sidebar label with this is what lets a reader follow such a citation without counting rows or
 * knowing that filenames exist — the URL still drops the prefix (see `slugFromFilename`).
 */
export function lessonNumberFromFilename(name) {
  if (name === 'README.md' || name in SUPPORTING_ORDER) return null;
  const m = name.match(/^(\d+)([a-z])?-/);
  return m ? `${m[1]}${m[2] ?? ''}` : null;
}

/** The lesson number as it sits in a sidebar row, ahead of the label. */
export const numberedLabel = (number, label) => (number ? `${number} · ${label}` : label);

/** Markdown inline formatting -> plain text, for frontmatter values Starlight renders as text. */
export function plainText(md) {
  return md
    .replace(/!\[[^\]]*\]\([^)]*\)/g, '')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/`([^`]*)`/g, '$1')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/(?<![\w*])\*([^*\n]+)\*(?![\w*])/g, '$1')
    .replace(/\s+/g, ' ')
    .trim();
}

export function truncate(text, max = 158) {
  if (text.length <= max) return text;
  const cut = text.slice(0, max);
  const at = cut.lastIndexOf(' ');
  const kept = at > max * 0.6 ? cut.slice(0, at) : cut;
  return `${kept.replace(/[\s.,;:—-]+$/, '')}...`;
}

/**
 * Abbreviations whose full stop does not end a sentence. Without this, `summarise` would cut a
 * description at "e.g." and hand back half a clause.
 */
export const ABBREV_RE = /(?:e\.g|i\.e|etc|vs|approx|cf|Dr|Mr|Ms|St|No|Fig)\.$/i;

/**
 * A page's meta description is what Google, a social card and Starlight's own search all show, so it
 * needs to be a complete thought. Truncating the opening paragraph at a fixed 158 characters gave us
 * 61 of 66 pages ending mid-clause — "the line for `/` — the one under your feet this whole act —
 * said something..." — which reads as broken rather than brief.
 *
 * So: keep whole sentences, adding them while the result still fits. Only when the very first
 * sentence is itself over the limit do we fall back to `truncate`'s word-boundary ellipsis, because
 * then there is no sentence boundary to stop at.
 *
 * Splitting on "sentence-final punctuation followed by whitespace" is safe for this corpus: a path
 * like `/proc/net/tcp` and a version like `1.1` have no space after the dot, so they survive intact.
 */
export function summarise(text, max = 158) {
  const trimmed = text.trim();
  if (trimmed.length <= max) return trimmed;

  const parts = trimmed.split(/(?<=[.?!])\s+/);
  let out = '';
  for (let i = 0; i < parts.length; i++) {
    let piece = parts[i];
    while (ABBREV_RE.test(piece) && i + 1 < parts.length) piece += ` ${parts[++i]}`;
    const candidate = out ? `${out} ${piece}` : piece;
    if (candidate.length > max) break;
    out = candidate;
  }
  return out || truncate(trimmed, max);
}

/**
 * A sidebar label from the page title. Titles here often read `Topic — a clause explaining it`;
 * that clause is a subtitle, so drop it when the whole thing is too long to sit in a sidebar.
 *
 * The threshold counts the title alone, not the lesson number prefixed to it afterwards: several
 * titles with no em dash to cut sit in the sidebar at fifty-odd characters already, so this is a rule
 * about dropping subtitles, not a hard width. Charging the number against it re-trimmed exactly one
 * label ("CNI — the veth-pair installer" down to "CNI"), which is a worse row, not a narrower one.
 */
export function labelFromTitle(title) {
  let label = title.replace(/\s*\([^)]*\)\s*$/, '').trim();
  if (label.length > 32 && label.includes('—')) label = label.split('—')[0].trim();
  return label;
}

export const MARK_RE = /@@X(\d+)@@/g;
export const mark = (i) => `@@X${i}@@`;

/**
 * Replace fenced code blocks with opaque markers so nothing downstream can rewrite a shell command.
 * Line-based rather than one big regex, because the course also fences code *inside* blockquotes
 * (`> ```) — the fence line has a `>` prefix that a simple indent-anchored pattern would miss.
 */
export function maskFences(text, stash = []) {
  const lines = text.split('\n');
  const out = [];
  for (let i = 0; i < lines.length; i++) {
    const open = lines[i].match(/^(?:\s*>)*\s*(`{3,}|~{3,})/);
    if (!open) {
      out.push(lines[i]);
      continue;
    }
    const fence = open[1];
    const closer = new RegExp(`^(?:\\s*>)*\\s*\\${fence[0]}{${fence.length},}\\s*$`);
    const buf = [lines[i++]];
    while (i < lines.length && !closer.test(lines[i])) buf.push(lines[i++]);
    if (i < lines.length) buf.push(lines[i]);
    stash.push(buf.join('\n'));
    out.push(mark(stash.length - 1));
  }
  return [out.join('\n'), stash];
}

/** Fenced blocks *and* inline code spans — every place a `](...)` must be left alone. */
export function maskCode(text) {
  const [fenced, stash] = maskFences(text);
  const masked = fenced.replace(/`[^`\n]+`/g, (m) => {
    stash.push(m);
    return mark(stash.length - 1);
  });
  return [masked, stash];
}

export function unmask(text, stash) {
  return text.replace(MARK_RE, (_, i) => stash[Number(i)]);
}
