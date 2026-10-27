"""The lesson shape since the Act V rebuild, enforced by a ratchet.

Every lesson: each shell block says where it runs (`# [mac]`, `# [lab]`, `# [node: …]`,
`# [pod: …]`); a
**New words** line with at most five terms; a *Check yourself*; a **Where you are now**; tables of
at most four columns (wider ones break on the site); and prose within the budget.

Acts written before the rebuild violate much of this, so `ratchet.py` records each file's current
count and only an increase fails. A rebuilt act sits at zero and stays there; a new lesson starts
at zero.
"""
from __future__ import annotations
import math, re

from ..corpus import fences, is_lesson, prose_words, read, tables
from ..model import FAIL, WARN, Finding
from ..paths import rel
from .. import ratchet
from .terms import undefined_acronyms

SHELL_INFO = {"bash", "sh", "shell", "console", "zsh"}
LOCATION_RE = re.compile(r"^\s*#\s*\[(mac|node|pod|lab)[^\]]*\]")
NEW_WORDS_RE = re.compile(r"^\*\*New words:?\*\*:?(.*)$", re.MULTILINE)
MAX_NEW_WORDS = 5
MAX_TABLE_COLUMNS = 4
PROSE_BUDGET = 2_000          # words outside code; the target is 1,500–2,000
PROSE_STEP = 100              # the ratchet counts overage in steps, so a small fix still fits


def measure(path: str) -> dict[str, tuple[int, int | None, str]]:
    """rule -> (count, first line, detail) for one lesson."""
    t = read(path)
    out: dict[str, tuple[int, int | None, str]] = {}

    unlabelled = [ln for ln, info, body in fences(t)
                  if info in SHELL_INFO and not LOCATION_RE.match(body)]
    if unlabelled:
        out["lesson.command-location"] = (
            len(unlabelled), unlabelled[0],
            f"{len(unlabelled)} shell block(s) do not say where they run — start each with "
            f"`# [mac]`, `# [lab]`, `# [node: …]` or `# [pod: …]`")

    m = NEW_WORDS_RE.search(t)
    if not m:
        out["lesson.new-words"] = (1, None, "no **New words:** line (write `none` if there are none)")
    else:
        terms = [x for x in m.group(1).split("·") if x.strip()]
        if len(terms) > MAX_NEW_WORDS:
            line = t[:m.start()].count("\n") + 1
            out["lesson.new-words"] = (1, line, f"{len(terms)} new words (max {MAX_NEW_WORDS}) — "
                                                f"split the lesson")

    if "check yourself" not in t.lower():
        out["lesson.check-yourself"] = (1, None, "no *Check yourself* question")
    if "where you are now" not in t.lower():
        out["lesson.where-you-are-now"] = (1, None, "no **Where you are now** paragraph")

    wide = [(ln, n) for ln, n in tables(t) if n > MAX_TABLE_COLUMNS]
    if wide:
        out["lesson.table-columns"] = (
            len(wide), wide[0][0],
            f"{len(wide)} table(s) wider than {MAX_TABLE_COLUMNS} columns — they break on the site")

    words = prose_words(t)
    if words > PROSE_BUDGET:
        steps = math.ceil((words - PROSE_BUDGET) / PROSE_STEP)
        out["lesson.prose-length"] = (
            steps, None, f"{words:,} words of prose (budget {PROSE_BUDGET:,}) — split it rather "
                         f"than let it grow")

    bare = undefined_acronyms(path)
    if bare:
        shown = ", ".join(bare[:6]) + (" …" if len(bare) > 6 else "")
        out["terms.undefined-acronym"] = (
            len(bare), None, f"{len(bare)} acronym(s) never spelled out here or in an earlier "
                             f"lesson: {shown} — write each out once, as `Name (ACR)`")
    return out


RULES = ("lesson.command-location", "lesson.new-words", "lesson.check-yourself",
         "lesson.where-you-are-now", "lesson.table-columns", "lesson.prose-length",
         "terms.undefined-acronym")


def measure_all(files) -> dict[tuple[str, str], int]:
    return {(rel(f), rule): n
            for f in files if is_lesson(f)
            for rule, (n, _line, _d) in measure(f).items()}


def _check(rule: str):
    def check(files) -> list[Finding]:
        base = ratchet.load()
        out = []
        for f in files:
            if not is_lesson(f):
                continue
            r = rel(f)
            n, line, detail = measure(f).get(rule, (0, None, ""))
            allowed = base.get((r, rule), 0)
            if n > allowed:
                was = f" (baseline {allowed})" if allowed else ""
                out.append(Finding(rule, FAIL, f"{detail}{was}", path=r, line=line))
            elif n < allowed:
                out.append(Finding(rule, WARN, f"improved to {n} from a baseline of {allowed} — "
                                               f"lock it in: python3 -m harness --tighten-baseline",
                                   path=r))
        return out
    check.__name__ = f"check_{rule.split('.')[1].replace('-', '_')}"
    return check


CHECKS = {rule: _check(rule) for rule in RULES}


def check_baseline_entries(_files=None) -> list[Finding]:
    """A baseline line for a file that no longer exists is a stale exception."""
    import os
    from ..paths import REPO
    return [Finding("lesson.baseline-stale", WARN,
                    f"baseline.tsv allows {n} `{rule}` for {path}, which no longer exists — "
                    f"run --tighten-baseline", path="tools/harness/baseline.tsv")
            for (path, rule), n in sorted(ratchet.load().items())
            if not os.path.exists(os.path.join(REPO, path))]
