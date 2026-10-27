"""The curriculum graph, checked: well-formed, acyclic, in order, and agreeing with the lessons.

* `curriculum.schema` — every id resolves; every lesson path is well formed and either exists or
  is planned; a planned lesson's `teaches` and the concepts' `introduced` agree.
* `curriculum.acyclic` — no concept needs itself through a chain.
* `curriculum.order` — nothing is needed before it is introduced: by a concept, by a planned
  lesson, or by a capstone phase at the act it follows.
* `curriculum.new-words` — a lesson's **New words** introduce only concepts introduced there,
  unless declared under `reintroduced`; terms the graph does not know are reported.
* `curriculum.planned-built` — a planned lesson whose file now exists should leave `planned`.
"""
from __future__ import annotations
import os

from ..corpus import is_lesson
from ..curriculum import (ID_RE, act_end, built, by_term, load, new_words, position)
from ..model import FAIL, WARN, Finding, reporter
from ..paths import COURSE, CURRICULUM_JSON, rel

CUR = rel(CURRICULUM_JSON)


def _lesson_ok(data, lesson: str) -> bool:
    return position(lesson) is not None and (built(lesson) or lesson in data.planned)


def check_schema(_files=None) -> list[Finding]:
    fail = reporter("curriculum.schema", FAIL, path=CUR)
    data = load()
    if data is None:
        return [fail("data/curriculum.json is missing")]
    out = []
    for cid, c in data.concepts.items():
        if not ID_RE.match(cid):
            out.append(fail(f"concept id {cid!r} is not kebab-case"))
        if not c.get("name"):
            out.append(fail(f"concept {cid} has no name"))
        lesson = c.get("introduced", "")
        if not _lesson_ok(data, lesson):
            out.append(fail(f"concept {cid} is introduced in {lesson!r}, which is neither a "
                            f"lesson file nor a planned lesson"))
        elif lesson in data.planned and cid not in data.planned[lesson].get("teaches", []):
            out.append(fail(f"concept {cid} is introduced in planned {lesson}, whose `teaches` "
                            f"does not list it"))
        for need in c.get("needs", []):
            if need not in data.concepts:
                out.append(fail(f"concept {cid} needs unknown concept {need!r}"))
        for again in c.get("reintroduced", {}):
            if not _lesson_ok(data, again):
                out.append(fail(f"concept {cid} is reintroduced in {again!r}, which is not a lesson"))
    for lesson, p in data.planned.items():
        if position(lesson) is None:
            out.append(fail(f"planned lesson {lesson!r} is not an act-N-…/NN-….md path"))
        for key in ("title", "use_case"):
            if not p.get(key):
                out.append(fail(f"planned {lesson} has no {key} — every lesson opens on a use case"))
        for cid in p.get("teaches", []):
            if cid not in data.concepts:
                out.append(fail(f"planned {lesson} teaches unknown concept {cid!r}"))
            elif data.concepts[cid].get("introduced") != lesson:
                out.append(fail(f"planned {lesson} teaches {cid}, but the concept says it is "
                                f"introduced in {data.concepts[cid].get('introduced')}"))
        if len(p.get("teaches", [])) > 5:
            out.append(fail(f"planned {lesson} teaches {len(p['teaches'])} concepts (max 5) — "
                            f"split it"))
        for cid in p.get("needs", []):
            if cid not in data.concepts:
                out.append(fail(f"planned {lesson} needs unknown concept {cid!r}"))
        for cap in p.get("unlocks", []):
            if cap not in data.capstone:
                out.append(fail(f"planned {lesson} unlocks unknown phase {cap!r}"))
    for cap, phase in data.capstone.items():
        after = phase.get("after", "")
        if not os.path.isdir(os.path.join(COURSE, after)) and not after.startswith("act-"):
            out.append(fail(f"{cap} follows {after!r}, which is not an act"))
        for cid in phase.get("needs", []):
            if cid not in data.concepts:
                out.append(fail(f"{cap} needs unknown concept {cid!r}"))
    return out


def check_acyclic(_files=None) -> list[Finding]:
    data = load()
    if data is None:
        return []
    fail = reporter("curriculum.acyclic", FAIL, path=CUR)
    state: dict[str, int] = {}
    out: list[Finding] = []

    def visit(cid: str, trail: list[str]) -> None:
        if state.get(cid) == 2:
            return
        if state.get(cid) == 1:
            loop = trail[trail.index(cid):] + [cid]
            out.append(fail("prerequisite cycle: " + " → ".join(loop)))
            return
        state[cid] = 1
        for need in data.concepts.get(cid, {}).get("needs", []):
            if need in data.concepts:
                visit(need, trail + [cid])
        state[cid] = 2

    for cid in sorted(data.concepts):
        visit(cid, [])
    return out


def check_order(_files=None) -> list[Finding]:
    data = load()
    if data is None:
        return []
    fail = reporter("curriculum.order", FAIL, path=CUR)
    out = []

    def pos(cid: str):
        return position(data.concepts.get(cid, {}).get("introduced", ""))

    for cid, c in sorted(data.concepts.items()):
        here = pos(cid)
        for need in c.get("needs", []):
            there = pos(need)
            if here and there and there > here:
                out.append(fail(f"{cid} ({c['introduced']}) needs {need}, which is only "
                                f"introduced later, in {data.concepts[need]['introduced']}"))
    for lesson, p in sorted(data.planned.items()):
        here = position(lesson)
        for need in p.get("needs", []):
            there = pos(need)
            if here and there and there >= here:
                out.append(fail(f"planned {lesson} needs {need}, which is introduced at or after "
                                f"it, in {data.concepts[need]['introduced']}"))
    for cap, phase in sorted(data.capstone.items()):
        end = act_end(phase.get("after", "act-0-x"))
        for need in phase.get("needs", []):
            there = pos(need)
            if there and there > end:
                out.append(fail(f"{cap} runs after {phase['after']} but needs {need}, which is "
                                f"introduced later, in {data.concepts[need]['introduced']}"))
    return out


def check_new_words(files) -> list[Finding]:
    data = load()
    if data is None:
        return []
    terms = by_term(data)
    out = []
    for f in files:
        if not is_lesson(f):
            continue
        lesson = os.path.relpath(f, COURSE)
        for term, line in new_words(f) or []:
            cid = terms.get(term)
            if cid is None:
                out.append(Finding("curriculum.new-words", WARN,
                                   f"New word {term!r} is not a concept in curriculum.json",
                                   path=rel(f), line=line))
                continue
            c = data.concepts[cid]
            if c.get("introduced") != lesson and lesson not in c.get("reintroduced", {}):
                out.append(Finding("curriculum.new-words", FAIL,
                                   f"New word {term!r} is introduced in {c.get('introduced')} — "
                                   f"drop it here, or declare it under `reintroduced` with a reason",
                                   path=rel(f), line=line))
    return out


def check_planned_built(_files=None) -> list[Finding]:
    data = load()
    if data is None:
        return []
    warn = reporter("curriculum.planned-built", WARN, path=CUR)
    return [warn(f"{lesson} is listed as planned but now exists — remove it from `planned` "
                 f"(its concepts keep their `introduced`)")
            for lesson in sorted(data.planned) if built(lesson)]


def check_page_in_sync(_files=None) -> list[Finding]:
    from ..curriculum_page import PAGE, render
    if load() is None:
        return []
    current = open(PAGE, encoding="utf-8").read() if os.path.exists(PAGE) else ""
    if current != render():
        return [Finding("curriculum.page-in-sync", WARN,
                        "docs/curriculum.md is out of date with curriculum.json — run "
                        "python3 tools/gen_curriculum.py", path=rel(PAGE))]
    return []
