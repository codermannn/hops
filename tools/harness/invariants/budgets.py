"""Budgets: nothing in this repo, the harness included, grows without a ceiling.

Thresholds are measured, not chosen: each sits a little above the largest thing that exists, so a
legitimate edit does not trip it and a doubling does.

* Harness modules: ceiling **350** lines. A file you cannot hold in your head is a file whose
  duplication you cannot see.
* Lessons: ceiling **10,000** words including code. Rebuilt acts have the tighter prose budget
  in `shape_v2.py`.
"""
from __future__ import annotations
import glob, os

from .. import paths
from ..corpus import lesson_files, read
from ..model import FAIL, WARN, Finding, reporter
from ..paths import HARNESS, REPO, rel

MAX_MODULE_LINES = 350
MAX_LESSON_WORDS = 10_000


def check_module_budget(_files=None) -> list[Finding]:
    fail = reporter("budget.harness-module-lines", FAIL)
    out = []
    for path in sorted(glob.glob(os.path.join(HARNESS, "**", "*.py"), recursive=True)):
        n = len(read(path).split("\n"))
        if n > MAX_MODULE_LINES:
            out.append(fail(f"{n} lines (ceiling {MAX_MODULE_LINES}) — split it by concern",
                            path=os.path.relpath(path, paths.TOOLS), line=MAX_MODULE_LINES))
    return out


def check_lesson_budget(_files=None) -> list[Finding]:
    warn = reporter("budget.lesson-words", WARN)
    out = []
    for path in lesson_files():
        n = len(read(path).split())
        if n > MAX_LESSON_WORDS:
            out.append(warn(f"{n:,} words (ceiling {MAX_LESSON_WORDS:,}) — two lessons wearing "
                            f"one filename; split it", path=rel(path)))
    return out


def check_declared_paths(_files=None) -> list[Finding]:
    """Every upper-case path in `paths.py` must exist: a checker whose target has moved does not
    complain, it passes, and a green run that checked nothing is the worst available outcome."""
    fail = reporter("budget.declared-path-exists", FAIL)
    out = []
    for name in sorted(dir(paths)):
        if name.startswith("_") or not name.isupper():
            continue
        value = getattr(paths, name)
        for cand in (value.values() if isinstance(value, dict) else [value]):
            if isinstance(cand, str) and cand.startswith(REPO) and not os.path.exists(cand):
                out.append(fail(f"paths.{name} points at {rel(cand)}, which does not exist — "
                                f"every invariant reading it is checking nothing"))
    return out
