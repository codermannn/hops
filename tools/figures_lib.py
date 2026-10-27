"""figures_lib.py — every size figure the course quotes, measured once.

`words()` stays in `routes_lib.py` (the one definition of a word). This module adds the other things
a reader is told about the course — diagrams, code snippets, command output — counted from the same
Markdown, and rolls all of it up per lesson, per act, per route step and for the whole course.
`gen_figures.py` writes the result to `data/figures.json`; nothing else should count these by hand.

What each count means
---------------------
- **diagram**   a fenced block tagged `mermaid`.
- **snippet**   a fenced block tagged with any other language (`bash`, `yaml`, `json`, `c`, …): code
                or config the reader runs or reads.
- **output**    an untagged fenced block of quoted output.
- **picture**   an untagged block drawn with box characters or arrows (an ASCII diagram). Told
                apart from output by those characters only, so a table of output is never one.
- **flow_cues** per lesson: arrows and words like *then*, *hop*, *path*, *between* in the prose.
                A rough cue that a flow is being described in words; only used to rank `--gaps`.

A fence may be indented or sit inside a blockquote (`> ```bash`); both are counted.
"""
from __future__ import annotations
import glob, os, re

import routes_lib as rl

FENCE_RE = re.compile(r"^\s*(?:>\s*)*`{3,}(\S*)\s*$")
FENCE_ANY_RE = re.compile(r"^\s*(?:>\s*)*`{3,}")
# An untagged block drawn with box characters or arrows is a picture, not quoted output.
PICTURE_RE = re.compile(r"[┌┐└┘├┤┬┴┼│─╭╮╰╯▶▼▲◀]|^\s*\+-{2,}\+|-{2,}>|<-{2,}", re.MULTILINE)
FLOW_RE = re.compile(r"→|\bthen\b|\bhop\b|\bpath\b|\bbetween\b|\bvs\.?\b|\bversus\b", re.IGNORECASE)


def count_fences(text: str) -> dict[str, int]:
    """{'diagrams', 'snippets', 'outputs'} for one file's text."""
    out = {"diagrams": 0, "snippets": 0, "outputs": 0, "pictures": 0}
    open_, body = False, []
    for line in text.split("\n"):
        if not open_:
            m = FENCE_RE.match(line)
            if not m:
                continue
            info = m.group(1).lower()
            key = "diagrams" if info == "mermaid" else "snippets" if info else "outputs"
            out[key] += 1
            open_, body = True, []
        elif FENCE_ANY_RE.match(line):
            if key == "outputs" and PICTURE_RE.search("\n".join(body)):
                out["outputs"] -= 1
                out["pictures"] += 1
            open_ = False
        else:
            body.append(line)
    return out


def lesson_figures(path: str) -> dict[str, int]:
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    prose = re.sub(r"^\s*(?:>\s*)*`{3,}.*?^\s*(?:>\s*)*`{3,}\s*$", "", text, flags=re.M | re.S)
    return {"words": len(text.split()), **count_fences(text), "flow_cues": len(FLOW_RE.findall(prose))}


def course_files() -> list[str]:
    return sorted(glob.glob(os.path.join(rl.COURSE, "**", "*.md"), recursive=True))


def _sum(rows) -> dict[str, int]:
    tot = {"words": 0, "diagrams": 0, "snippets": 0, "outputs": 0, "pictures": 0}
    for r in rows:
        for k in tot:
            tot[k] += r[k]
    return tot


def measure() -> dict:
    """The whole figures document."""
    lessons = {os.path.relpath(p, rl.COURSE): lesson_figures(p) for p in course_files()}
    acts: dict[str, dict] = {}
    for key, fig in lessons.items():
        top = key.split("/", 1)[0] if "/" in key else "(root)"
        acts.setdefault(top, []).append(fig)
    acts = {a: {**_sum(rows), "files": len(rows)} for a, rows in sorted(acts.items())}

    course = {**_sum(lessons.values()), "files": len(lessons)}

    routes: dict[str, dict] = {}
    for rid, route in rl.load().items():
        steps = []
        for step in route["steps"]:
            files = [os.path.relpath(p, rl.COURSE) for p in rl.step_files(step)]
            steps.append({"n": step["n"], "counted": step.get("count", True),
                          "drills": rl.step_drill_count(step),
                          **_sum(lessons[f] for f in files if f in lessons)})
        counted = [s for s in steps if s["counted"]]
        entry = {"name": route["name"], "page": route["page"], "steps": steps,
                 "path": {**_sum(counted), "drills": sum(s["drills"] for s in counted)}}
        if route["kind"] == "split":
            entry["optional"] = {"words": rl.optional_words(route)}
            entry["optional"]["pct"] = round(entry["optional"]["words"] / course["words"] * 100, 1)
        routes[rid] = entry
    return {"course": course, "acts": acts, "routes": routes, "lessons": lessons}
