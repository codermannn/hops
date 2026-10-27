"""Exceptions that no longer except anything.

Every entry in `exceptions.py` claims a rule does not apply somewhere. When the claim stops being
true — the lesson gained a prediction, the file was renamed, the tool is taught earlier now — the
entry is reported, so the exceptions list can only shrink to what is true.
"""
from __future__ import annotations
import os

from ..corpus import has, read
from ..exceptions import DIAGNOSE_EXEMPT, PREDICTION_EXEMPT, RIVER_BASELINE, RIVER_SEEDS
from ..model import PREDICTION_MARKERS, WARN, Finding, reporter
from ..paths import COURSE
from .river import uphill_uses

EXC = "tools/harness/exceptions.py"


def check_unused_exceptions(_files=None) -> list[Finding]:
    warn = reporter("exceptions.unused", WARN, path=EXC)
    out = []
    for lesson in sorted(PREDICTION_EXEMPT):
        p = os.path.join(COURSE, lesson)
        if not os.path.exists(p):
            out.append(warn(f"PREDICTION_EXEMPT names {lesson}, which does not exist"))
        elif has(read(p), PREDICTION_MARKERS):
            out.append(warn(f"PREDICTION_EXEMPT names {lesson}, which now has a prediction"))
    for act in sorted(DIAGNOSE_EXEMPT):
        if os.path.exists(os.path.join(COURSE, act, "diagnose.md")):
            out.append(warn(f"DIAGNOSE_EXEMPT names {act}, which now has a diagnose.md"))
    uphill = uphill_uses()
    for tool in sorted(RIVER_BASELINE):
        if not any(t == tool for t, _u, _i in uphill):
            out.append(warn(f"RIVER_BASELINE names `{tool}`, which no lesson uses ahead of its "
                            f"introduction — the entry excuses nothing"))
    for (tool, where), _why in sorted(RIVER_SEEDS.items()):
        if not any(t == tool and where in u for t, u, _i in uphill):
            out.append(warn(f"RIVER_SEEDS names `{tool}` in {where}, which is no longer uphill"))
    return out
