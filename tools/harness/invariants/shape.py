"""The shape every lesson shares: it asks before it tells, and it closes its rung of the ladder.

A prediction the reader commits to, a milestone to self-assess against, a pointer to the next
question, and a cap on the milestone so it stays a check rather than becoming a recap. The
stricter shape of rebuilt acts is in `shape_v2.py`.
"""
from __future__ import annotations
import os, re

from ..corpus import has, is_lesson, line_of, read
from ..exceptions import DIAGNOSE_EXEMPT, PREDICTION_EXEMPT
from ..model import (FAIL, FORWARD_MARKERS, MILESTONE_MARKERS, MILESTONE_MAX_WORDS,
                     PREDICTION_MARKERS, Finding, act_dirs, reporter)
from ..paths import COURSE, rel

ACT_FILES = ("README.md", "test-yourself.md", "diagnose.md")


def check_act_shape(_files) -> list[Finding]:
    fail = reporter("shape.act-files", FAIL)
    out = []
    for act in act_dirs():
        for fn in ACT_FILES:
            if fn == "diagnose.md" and act in DIAGNOSE_EXEMPT:
                continue
            if not os.path.exists(os.path.join(COURSE, act, fn)):
                out.append(fail(f"{act} is missing {fn}",
                                path=rel(os.path.join(COURSE, act))))
    return out


def check_prediction(files) -> list[Finding]:
    fail = reporter("shape.predict-first", FAIL)
    out = []
    for f in files:
        if not is_lesson(f) or os.path.relpath(f, COURSE) in PREDICTION_EXEMPT:
            continue
        if not has(read(f), PREDICTION_MARKERS):
            out.append(fail("no 'Predict first' in this lesson (add one, or declare it in "
                            "exceptions.PREDICTION_EXEMPT with a reason)", path=rel(f)))
    return out


def check_ladder(files) -> list[Finding]:
    fail = reporter("shape.ladder", FAIL)
    out = []
    for f in files:
        if not is_lesson(f):
            continue
        t = read(f)
        if not has(t, MILESTONE_MARKERS):
            out.append(fail("no milestone ('You understand this when' / 'Where you are now' / …)",
                            path=rel(f)))
        if not has(t, FORWARD_MARKERS):
            out.append(fail("no forward pointer ('Next:' link)", path=rel(f)))
    return out


def check_milestone_length(files) -> list[Finding]:
    """A milestone block over the cap has become a recap; nobody self-assesses against a list.
    The cap sits above every milestone in the course (median 74 words)."""
    fail = reporter("shape.milestone-length", FAIL)
    out = []
    for f in files:
        if os.path.relpath(os.path.abspath(f), COURSE).startswith(os.pardir):
            continue
        lines = read(f).split("\n")
        i = 0
        while i < len(lines):
            if not (lines[i].startswith(">") and has(lines[i], MILESTONE_MARKERS)):
                i += 1
                continue
            start, block = i + 1, []
            while i < len(lines) and lines[i].startswith(">"):
                block.append(re.sub(r"^>\s?", "", lines[i]))
                i += 1
            words = len(" ".join(block).split())
            if words > MILESTONE_MAX_WORDS:
                out.append(fail(f"milestone block is {words} words (max {MILESTONE_MAX_WORDS}) — "
                                f"cut it to a check, or give the summary its own heading",
                                path=rel(f), line=start))
    return out
