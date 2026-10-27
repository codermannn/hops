"""Indexes and maps that describe the course, and go stale silently when it moves."""
from __future__ import annotations
import os

from ..corpus import lesson_files, read
from ..model import FAIL, WARN, Finding, reporter
from ..paths import JOURNEY_MAP, LESSON_INDEX, rel


def check_index_freshness(_files) -> list[Finding]:
    warn = reporter("index.freshness", WARN, path=rel(LESSON_INDEX))
    if not os.path.exists(LESSON_INDEX):
        return [reporter("index.freshness", FAIL)("lesson-index.md not found")]
    idx = read(LESSON_INDEX)
    out = []
    for f in lesson_files():
        base = os.path.basename(f)
        if base not in idx and base[:-3] not in idx:
            out.append(warn(f"{rel(f)} is not referenced in lesson-index.md"))
    return out


def check_map_vs_build(_files) -> list[Finding]:
    if not os.path.exists(JOURNEY_MAP):
        return [reporter("map.vs-build", FAIL)("docs/journey-map.md not found")]
    t = read(JOURNEY_MAP).lower()
    if "roadmap" not in t and "not yet written" not in t and "what's built" not in t:
        return [reporter("map.vs-build", WARN, path=rel(JOURNEY_MAP))(
            "journey-map.md has no 'what's built / roadmap' banner — unbuilt stages may read "
            "as built")]
    return []
