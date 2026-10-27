"""River: nothing may hand the reader a tool they have not been given yet.

Only fenced blocks count as uses. A fenced block is an instruction; an inline span is how a
sentence names a tool, and counting spans flags the course's deliberate seeds ("Act IV builds
it") as violations. A forward reference that is intended is declared in
`exceptions.RIVER_SEEDS` with its reason.
"""
from __future__ import annotations
import os

from ..corpus import LINK_RE, read, strip_code
from ..exceptions import RIVER_BASELINE, RIVER_SEEDS
from ..graph import PRE_COURSE, build
from ..model import WARN, Finding, reporter
from ..paths import CAPS_JSON, COURSE, rel


def uphill_uses() -> list[tuple[str, str, str]]:
    """(tool, lesson using it too early, where it is introduced), before exceptions."""
    g = build()
    out = []
    for tool in sorted(g.introduces):
        intro_order = g.intro_order[tool]
        for user in sorted(g.uses.get(tool, ())):
            if g.lessons[user].order < intro_order:
                out.append((tool, user, g.introduces[tool]))
    return out


def check_river(_files=None) -> list[Finding]:
    warn = reporter("river.no-uphill-tool", WARN)
    out = []
    for tool, user, intro in uphill_uses():
        if tool in RIVER_BASELINE or any(t == tool and s in user for t, s in RIVER_SEEDS):
            continue
        where = "lab setup" if intro == PRE_COURSE else intro
        out.append(warn(f"`{tool}` is run in a fenced block here, but its earliest citation in "
                        f"capabilities.json is {where} — fix the citation, or declare the seed "
                        f"in exceptions.RIVER_SEEDS with a reason", path=user))
    return out


def check_course_citations(_files=None) -> list[Finding]:
    """Every `course[]` citation in capabilities.json must name a lesson that exists."""
    warn = reporter("graph.course-citation-resolves", WARN, path=rel(CAPS_JSON))
    return [warn(f"`{tool}` cites {act!r} / {lesson!r}, which resolves to no lesson file")
            for tool, act, lesson in build().unresolved]


def check_lesson_reachable(_files=None) -> list[Finding]:
    """A lesson nothing links to is a lesson no reader arrives at."""
    g = build()
    linked: set[str] = set()
    for targets in g.cites.values():
        linked |= targets
    for act in sorted({l.act for l in g.lessons.values()}):
        readme = os.path.join(COURSE, act, "README.md")
        if not os.path.exists(readme):
            continue
        for t in LINK_RE.findall(strip_code(read(readme))):
            t = t.strip().split("#")[0]
            if t and not t.startswith(("http", "mailto")):
                linked.add(rel(os.path.normpath(os.path.join(os.path.dirname(readme), t))))
    warn = reporter("graph.lesson-reachable", WARN)
    return [warn("linked from no README and no other lesson — a reader following the course "
                 "has no route to it", path=r)
            for r in sorted(g.lessons) if r not in linked]
