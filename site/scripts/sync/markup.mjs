// sync-content — Markdown tagging passes: code fences, callouts, answer-first lines, nav, figures, metering.
import { MARK_RE, maskFences } from './text.mjs';

// -- Code fence languages ------------------------------------------------------

/**
 * The course writes almost every code block as a bare ``` fence, which Shiki renders as `plaintext`:
 * one flat colour, no highlighting. Tagging them all as `bash` would be worse than doing nothing,
 * because those fences are heterogeneous — roughly 56% are commands, and the rest are command
 * *output*, ASCII diagrams and fd listings.
 *
 * So this classifier is deliberately high-precision and low-recall: a fence becomes `bash` only when
 * every non-empty line is confidently a command. Anything uncertain stays plaintext. Leaving output
 * uncoloured is also the pedagogically correct default — this course teaches you to read raw kernel
 * output, and syntax colour would imply a structure that isn't there.
 *
 * The source files keep their bare fences; this only affects the generated site.
 */
export const SHELL_COMMANDS = new Set(
  `
ip iptables ip6tables nft curl wget cat ls docker kubectl ping ping6 dig drill dog host
tcpdump ss netstat nc ncat socat conntrack arp arping ethtool bridge tc nsenter unshare mount findmnt
umount df stat ln rm mkdir touch echo printf export exec cd pwd sleep kill strace ltrace ps
bpftrace nmap python3 python make gcc cc bash sh sudo kind helm openssl base64 xxd od hexdump
awk sed grep cut sort uniq head tail wc tr tee seq watch dhclient resolvectl systemctl journalctl modprobe sysctl setpriv
traceroute mtr nslookup lsof prlimit ulimit chmod chown id whoami uname hostname date env true
eza bat fd rg jq yq cilium hubble crictl getent
iptables-save iptables-restore etcdctl etcdutl kubeadm runc capsh getpcaps apparmor_parser trivy cosign crane kube-bench falco kyverno
kustomize wg nstat bpftool devlink ipvsadm ipset scapy tracepath pkill timeout xargs readlink
ctr containerd skopeo umoci apk buildctl buildkitd
pwru retis tshark iperf3 pgrep ifconfig nettop scutil dscacheutil pfctl lsns
prometheus promtool logcli amtool grafana alertmanager loki
`
    .trim()
    .split(/\s+/),
);

/** Box-drawing and arrow glyphs: a sure sign the block is a diagram, not a command. */
export const BOX_DRAWING = /[─-╿▲▼◄►←-↓]/;

export function looksLikeCommands(body) {
  const lines = body.split('\n').filter((l) => l.trim() !== '');
  if (lines.length === 0) return false;

  let sawCommand = false;
  for (const line of lines) {
    if (BOX_DRAWING.test(line)) return false;
    const s = line.trim();
    if (s.startsWith('#')) continue; // a comment is fine inside a command block
    if (/^([|=<*.]|\+-|--)/.test(s)) return false; // table rule, diff, prose punctuation
    const token = s
      .split(/\s+/)[0]
      .replace(/^[$(]+/, '')
      .replace(/[;|]+$/, '');
    if (SHELL_COMMANDS.has(token) || /^[A-Za-z_][A-Za-z0-9_]*=\S*$/.test(token)) {
      sawCommand = true;
      continue;
    }
    return false;
  }
  return sawCommand;
}

/** Rewrite bare opening fences to ```bash where the body classifies as commands. */
export function tagCodeFences(body) {
  const lines = body.split('\n');
  const out = [];

  for (let i = 0; i < lines.length; i++) {
    // Allow a blockquote prefix: the course fences commands inside `>` callouts too.
    const open = lines[i].match(/^((?:\s*>)*\s*)(`{3,}|~{3,})[ \t]*([A-Za-z0-9_+-]*)[ \t]*$/);
    if (!open) {
      out.push(lines[i]);
      continue;
    }

    const [, prefix, fence, lang] = open;
    const closer = new RegExp(`^(?:\\s*>)*\\s*\\${fence[0]}{${fence.length},}\\s*$`);
    const openLine = lines[i];
    const buf = [];
    i++;
    while (i < lines.length && !closer.test(lines[i])) buf.push(lines[i++]);
    const closeLine = i < lines.length ? lines[i] : null;

    // Strip any blockquote prefix before classifying the body.
    const stripped = buf.map((l) => l.replace(/^(\s*>)+\s?/, '')).join('\n');
    const tag = !lang && looksLikeCommands(stripped) ? 'bash' : lang;

    out.push(tag && !lang ? `${prefix}${fence}${tag}` : openLine, ...buf);
    if (closeLine !== null) out.push(closeLine);
  }

  return out.join('\n');
}

// -- Callouts ------------------------------------------------------------------

/**
 * The course carries its pedagogy in a handful of recurring blockquotes — `> **Predict first —**`
 * before an experiment, `> **Ticket:**` opening an on-call drill, and so on. On GitHub they all render
 * as the same grey bar. Here each kind gets its own colour and icon, so a reader can see at a glance
 * that they are being asked to commit to a prediction rather than just read on.
 *
 * The blockquote is wrapped in a div rather than converted to anything else: CommonMark parses
 * Markdown inside an HTML block as long as blank lines separate them, so every link, code fence and
 * emphasis inside the quote still works, and the source stays untouched.
 */
export const CALLOUT_KINDS = [
  [/^predict/i, 'predict'],
  // Two spellings of the same device: `Check yourself` mid-lesson, `Question N` on a test-yourself
  // page, where the numbering is the point and a generic lead would read oddly six times in a row.
  [/^check yourself|^question \d+/i, 'checkpoint'],
  [/^you understand this when you can/i, 'mastery'],
  [/^ticket\b/i, 'ticket'],
  [/^on your own machine/i, 'machine'],
  [/^where\b|^where you type this/i, 'where'],
  [/^the file\b/i, 'file'],
  [/^(this is a )?side ?road/i, 'sidenote'],
];

export function classifyCallout(label) {
  for (const [re, kind] of CALLOUT_KINDS) if (re.test(label)) return kind;
  return null;
}

export function tagCallouts(body) {
  const lines = body.split('\n');
  const out = [];

  for (let i = 0; i < lines.length; i++) {
    if (!/^\s*>/.test(lines[i])) {
      out.push(lines[i]);
      continue;
    }

    const start = i;
    while (i + 1 < lines.length && /^\s*>/.test(lines[i + 1])) i++;
    const quote = lines.slice(start, i + 1);

    const lead = quote[0].match(/^\s*>\s*\*\*(.+?)\*\*/);
    const kind = lead ? classifyCallout(lead[1].trim()) : null;

    if (!kind) {
      out.push(...quote);
      continue;
    }

    // Predictions and checkpoints get a custom element rather than a div, so Predict.astro and
    // Checkpoint.astro can add the interaction. Same classes either way, so with JavaScript off they
    // are the callouts they always were.
    const tag = kind === 'predict' ? 'kz-predict' : kind === 'checkpoint' ? 'kz-checkpoint' : 'div';

    // A checkpoint's answer is the `<details>` block written after the question, so the element has to
    // reach past the blockquote to take it in — otherwise the reveal ends up a sibling of the callout
    // and the self-grade row has nothing to attach to.
    const extra = [];
    if (kind === 'checkpoint') {
      let j = i + 1;
      while (j < lines.length && lines[j].trim() === '') j++;
      if (lines[j]?.trim().startsWith('<details')) {
        while (j < lines.length && !lines[j].trim().startsWith('</details>'))
          extra.push(lines[j++]);
        if (j < lines.length) {
          extra.push(lines[j]);
          i = j;
        } else {
          throw new Error('checkpoint: unterminated <details> after a "Check yourself" callout');
        }
      }
    }

    out.push(
      `<${tag} class="callout callout--${kind}">`,
      '',
      ...quote,
      ...(extra.length ? ['', ...extra] : []),
      '',
      `</${tag}>`,
    );
  }

  return out.join('\n');
}

// -- Answer-first lines --------------------------------------------------------

/** A paragraph that is nothing but one bold sentence — the shape of an answer-first line. */
export const ANSWER_RE = /^\*\*[^*\s].*\*\*$/;

/**
 * Give the answer-first line under a question heading its own visual treatment.
 *
 * Nearly every heading in this course is a *question*, which is the right way to open a section and
 * the wrong way to end up skimmable: the answer used to be somewhere inside the 150-word block
 * underneath, so a reader scanning the page got a list of questions and no answers. The lessons now
 * lead each section with a single bold sentence that answers its own heading, and this wraps that
 * sentence so it reads as a distinct kind of thing rather than just some bold text.
 *
 * On GitHub it stays a bold sentence, which is exactly right there — the source is untouched.
 *
 * Deliberately narrow: an H2–H4, then (past any blank lines) a *single* line that is entirely bold
 * and ends its paragraph. A bold lead-in to a longer paragraph — `**Predict first —** write down…` —
 * fails the "entirely bold" test, and a bold run inside a paragraph never starts one.
 */
export function tagAnswers(body) {
  const lines = body.split('\n');
  const out = [];
  let fence = null;

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const f = line.match(/^\s*(`{3,}|~{3,})/);

    // Track fences so a `# comment` inside a shell block is never read as a heading.
    if (fence) {
      out.push(line);
      if (f && f[1][0] === fence[0] && f[1].length >= fence.length) fence = null;
      continue;
    }
    out.push(line);
    if (f) {
      fence = f[1];
      continue;
    }
    if (!/^#{2,4}\s/.test(line)) continue;

    let j = i + 1;
    while (j < lines.length && lines[j].trim() === '') j++;
    if (j >= lines.length) continue;

    const candidate = lines[j].trim();
    const endsParagraph = j + 1 >= lines.length || lines[j + 1].trim() === '';
    if (!endsParagraph || !ANSWER_RE.test(candidate)) continue;

    // Blank lines inside the wrapper so CommonMark still renders the links and code spans in it.
    out.push(...lines.slice(i + 1, j), '<div class="answer">', '', candidate, '', '</div>');
    i = j;
  }

  return out.join('\n');
}

// -- Lesson nav ----------------------------------------------------------------

// The footer nav line, in the several shapes the course actually writes it:
//   ← Prev: **[…](…)** · ↑ **[Act I overview](…)** · Next: **[…](…)** →
//   ← Back to **[Act I overview](README.md)** · Next: **[Diagnose it →](…)**, then **[Act II →](…)**
//   → Next: **[…](…)**                          (the orientation lessons, which have no prev arm)
export const NAV_LINE_RE = /^(?:←|↑|→|Next:)/;

/**
 * Reshape or remove the footer nav line.
 *
 * On GitHub that line is exactly right: one line of plain text under a rule, and the only navigation
 * a file in a repo has. On the site it is mostly redundant — Starlight's `pagination: true` renders
 * prev/next cards immediately below it, and 75 of the 127 links across these lines point at exactly
 * the page one of those cards already points at. Stacking the line would have made a third copy.
 *
 * So where the section has an overview page, the whole block goes: prev/next are the cards' job, and
 * the one arm the cards never provide — the link up to the act overview — is now the page-title
 * eyebrow (`PageTitle.astro`), which is a better home for it anyway. Where the section has *no*
 * overview page there is no eyebrow link to inherit that job, so the line stays and is stacked one
 * destination per row: at a narrow width the interpuncts stop separating anything once a row wraps,
 * and three destinations read as one run-on sentence.
 *
 * The trailing `---` goes with it. It exists only to fence the nav off from the prose, so leaving it
 * behind would end every page on a dangling rule.
 *
 * Detection is deliberately narrow — the last non-empty line, starting with the course's own arrow or
 * `Next:`, and containing a link — so an ordinary paragraph is never caught. The source is untouched;
 * this only reshapes the projection.
 */
export function tagLessonNav(body, dest, sectionsWithOverview) {
  const lines = body.split('\n');

  let last = lines.length - 1;
  while (last >= 0 && lines[last].trim() === '') last--;
  if (last < 0) return body;

  const line = lines[last].trim();
  if (!NAV_LINE_RE.test(line) || !line.includes('](')) return body;

  // Drop the rule that fences the nav off, and any blank lines between the two.
  let cut = last - 1;
  while (cut >= 0 && lines[cut].trim() === '') cut--;
  if (cut >= 0 && /^-{3,}$/.test(lines[cut].trim())) cut--;
  else cut = last - 1;

  const before = lines.slice(0, cut + 1);
  const after = lines.slice(last + 1);

  if (sectionsWithOverview.has(dest.split('/')[0])) return [...before, ...after].join('\n');

  const arms = line
    .split(/\s+·\s+/)
    .map((a) => a.trim())
    .filter(Boolean);
  const block = [
    '',
    '<nav class="lesson-nav" aria-label="Lesson navigation">',
    '',
    // Blank lines around each arm so Markdown still renders it — the arms carry links and bold.
    ...arms.flatMap((a) => [a, '']),
    '</nav>',
  ];

  return [...before, ...block, ...after].join('\n');
}

// -- Figures -------------------------------------------------------------------

export const FIGURE_RE = /^\s*<!--\s*figure(?::\s*([a-z0-9-]+))?\s*-->\s*$/i;
export const ANNOTATE_RE = /^\s*<!--\s*annotate:\s*([a-z0-9-]+)\s*-->\s*$/i;

/**
 * `<!-- scrollytell -->` marks a page whose numbered stages should get a sticky descent tracker.
 *
 * Unlike the figure and annotate directives it annotates nothing beneath it — the element finds the
 * stages in the rendered DOM (see Scrollytell.astro) — so it is a standalone line rather than a fence
 * marker. GitHub hides it, as with the others.
 */
export const SCROLLY_RE = /^\s*<!--\s*scrollytell\s*-->\s*$/i;

/**
 * Upgrade a fenced ASCII diagram that a lesson has marked as a figure.
 *
 *   <!-- figure: tcp-handshake -->   ->  an animated <kz-diagram> built from that named spec
 *   <!-- figure -->                  ->  a framed diagram, ASCII left exactly as written
 *
 * The directive is an HTML comment on purpose: GitHub hides it and renders the ASCII underneath
 * unchanged, so the course Markdown stays the single source of truth and `check_pedagogy.py` sees
 * the same file it always did. Nothing about the diagram moves into this script — the ASCII stays
 * in the output as the element's own child and becomes its no-JS fallback.
 *
 * Why bother at all: outside Acts I and II the course carries its diagrams as ASCII inside bare
 * fences, which Shiki renders as flat monospace — visually identical to the command *output* blocks
 * either side of it. A reader can't tell a picture of the handshake from a paste of what tcpdump
 * printed. Framing them as figures is the fix; animating the few that are really about *ordering in
 * time* is the bonus.
 */
export function tagFigures(body, srcRel) {
  const lines = body.split('\n');
  const out = [];

  for (let i = 0; i < lines.length; i++) {
    if (SCROLLY_RE.test(lines[i])) {
      out.push('<kz-scrollytell></kz-scrollytell>');
      continue;
    }

    const annotate = lines[i].match(ANNOTATE_RE);
    const directive = annotate ?? lines[i].match(FIGURE_RE);
    if (!directive) {
      out.push(lines[i]);
      continue;
    }
    const spec = directive[1] ?? null;

    // The fence being annotated, past any blank lines the author left between the two.
    let j = i + 1;
    while (j < lines.length && lines[j].trim() === '') j++;
    const open = lines[j]?.match(/^\s*(`{3,}|~{3,})/);
    if (!open) {
      throw new Error(`${srcRel}: <!-- figure --> is not followed by a fenced block`);
    }

    const fence = open[1];
    const closer = new RegExp(`^\\s*\\${fence[0]}{${fence.length},}\\s*$`);
    const block = [lines[j++]];
    while (j < lines.length && !closer.test(lines[j])) block.push(lines[j++]);
    if (j >= lines.length) {
      throw new Error(`${srcRel}: unterminated fence after <!-- figure -->`);
    }
    block.push(lines[j]);

    // Blank lines around the fence so CommonMark still parses it as Markdown inside the HTML block.
    const [openTag, closeTag] = annotate
      ? [`<kz-annotate class="kz-figure" spec="${spec}">`, '</kz-annotate>']
      : spec
        ? [`<kz-diagram class="kz-figure" spec="${spec}">`, '</kz-diagram>']
        : ['<div class="kz-figure">', '</div>'];
    out.push(openTag, '', ...block, '', closeTag);
    i = j;
  }

  return out.join('\n');
}

// -- Lesson metering ----------------------------------------------------------

/**
 * Measure a lesson so the page can tell the reader what it is asking of them before they start.
 *
 * Computed here rather than in a component because this is the only place that sees the Markdown as
 * text: by the time Starlight renders a page, the body is a compiled component and counting its words
 * would mean re-parsing what this script already has in a string.
 *
 * `commands` counts fenced blocks the classifier tagged `bash` — so it is a count of *blocks to run*,
 * not lines, which is the number that predicts how long a lesson actually takes. Output blocks and
 * ASCII diagrams are excluded, which is exactly why `tagCodeFences` is deliberately high-precision.
 */
export function meterLesson(content) {
  const [masked, stash] = maskFences(content);

  // 180 wpm, not the usual 200–250: this is dense technical prose with hex to decode in it, and an
  // estimate that flatters the reader is worse than no estimate at all.
  const words = masked
    .replace(MARK_RE, ' ')
    .replace(/<\/?[a-z][^>]*>/gi, ' ')
    .split(/\s+/)
    .filter(Boolean).length;
  const minutes = Math.max(1, Math.round(words / 180));

  const commands = stash.filter((block) => /^(?:\s*>)*\s*`{3,}bash\b/.test(block)).length;

  // "Needs the lab" means the reader has to have a container running before the page is useful, which
  // the lessons signal by spelling out a `docker run` line or by driving a cluster with kubectl.
  const needsLab = /docker run|docker exec|kubectl |kind create/.test(content);

  return { minutes, commands, needsLab };
}
