"""Render `docs/curriculum.md` from `data/curriculum.json`.

The page is generated so it cannot drift: `curriculum.page-in-sync` compares it with `render()`.
Tables stay at two columns so they read on a phone.
"""
from __future__ import annotations
import os

from .corpus import read
from .curriculum import built, load, position
from .model import roman
from .paths import COURSE, CURRICULUM_MD

PAGE = CURRICULUM_MD


def _act_label(lesson: str) -> str:
    act, num = position(lesson) or (0, "")
    return f"Act {roman(act)} · {num}" if act else f"Orientation · {num}"


def _title(lesson: str) -> str:
    for line in read(os.path.join(COURSE, lesson)).split("\n"):
        if line.startswith("# "):
            return line[2:].strip().replace("|", "/")
    return os.path.basename(lesson)[:-3]


def _link(lesson: str) -> str:
    if built(lesson):
        return f"[{_act_label(lesson)} {_title(lesson)}](../course/{lesson})"
    title = load().planned.get(lesson, {}).get("title", os.path.basename(lesson))
    return f"{_act_label(lesson)} {title} *(planned)*"


def _concept(data, cid: str) -> str:
    c = data.concepts[cid]
    return f"{c['name']} — {_link(c['introduced'])}"


def render() -> str:
    data = load()
    by_position = lambda item: position(item[0]) or (99, "")
    concepts = data.concepts
    n_built = sum(1 for c in concepts.values() if built(c["introduced"]))
    out = [
        "# What is taught where",
        "",
        "The course's knowledge graph: each concept, the lesson that introduces it, and what the "
        "planned lessons and the capstone need. The harness checks that nothing is needed before "
        "it is introduced.",
        "",
        f"**Coverage:** {len(concepts)} concepts ({n_built} in built lessons, "
        f"{len(concepts) - n_built} planned), {len(data.planned)} planned lessons, "
        f"{len(data.capstone)} capstone phases. Coverage is partial by design: every concept in "
        f"Act V's New words, plus everything a planned lesson or capstone phase depends on.",
        "",
        "## Planned lessons, in reading order",
        "",
    ]
    for lesson, p in sorted(data.planned.items(), key=by_position):
        out += [f"### {_act_label(lesson)} — {p['title']}", "",
                f"*Use case:* {p['use_case']}", "",
                "**Teaches:** " + ", ".join(concepts[c]["name"] for c in p.get("teaches", [])), "",
                "**Needs:**", ""]
        out += [f"- {_concept(data, c)}" for c in p.get("needs", [])]
        if p.get("unlocks"):
            out += ["", "**Unlocks:** " + ", ".join(
                f"capstone phase {c.split('.')[1]}" for c in p["unlocks"])]
        out.append("")
    out += ["## The capstone", ""]
    for cap, phase in sorted(data.capstone.items(), key=lambda item: int(item[0].split(".")[1])):
        act = int(phase["after"].split("-")[1])
        out += [f"### Phase {cap.split('.')[1]} — after Act {roman(act)}", "", phase["name"], "",
                "**Needs:**", ""]
        out += [f"- {_concept(data, c)}" for c in phase.get("needs", [])]
        out.append("")
    out += ["## Concepts, by the lesson that introduces them", ""]
    groups: dict[str, list[str]] = {}
    for cid, c in concepts.items():
        groups.setdefault(c["introduced"], []).append(c["name"])
    current_act = None
    for lesson, names in sorted(groups.items(), key=by_position):
        act = (position(lesson) or (0, ""))[0]
        if act != current_act:
            current_act = act
            out += ["", f"### {'Act ' + roman(act) if act else 'Orientation'}", "",
                    "| Lesson | Introduces |", "|---|---|"]
        out.append(f"| {_link(lesson)} | {', '.join(names)} |")
    return "\n".join(out).rstrip() + "\n"
