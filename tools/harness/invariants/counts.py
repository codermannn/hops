"""The word counts the course publishes about itself, checked against measurement."""
from __future__ import annotations
import sys

from ..model import WARN, Finding, reporter
from ..paths import TOOLS


def check_wordcounts(_files=None) -> list[Finding]:
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    import remeasure   # an import failure is a harness.crash: the check must not pass silently
    warn = reporter("counts.published", WARN)
    out = []
    for _level, msg in remeasure.claim_issues():
        path = msg.split("wordcount: ", 1)[-1].split(" ", 1)[0]
        out.append(warn(msg, path=path if path.endswith(".md") else None))
    return out
