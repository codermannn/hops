"""The course as a graph of tools: where each is introduced, where it is used, what links where.

River ("nothing may hand the reader a tool they have not been given") is a reachability property
over this graph: order the lessons, mark where each tool is introduced (from the `course[]`
citations in `data/capabilities.json`), and any fenced-block use at a lower position is
uphill. Concepts that are not tools live in `curriculum.py`.
"""
from __future__ import annotations
import functools, json, os, re
from dataclasses import dataclass, field

from .corpus import LINK_RE, commands_only, lesson_files, read, strip_code
from .model import reading_order, roman
from .paths import CAPS_JSON, COURSE, REPO, rel

PRE_COURSE = "<lab setup>"   # introduced before lesson one; no lesson file to name
ACT_LABEL_RE = re.compile(r"^Act\s+([IVXL]+)\b")
LESSON_LABEL_RE = re.compile(r"^Lesson\s+(\d+)([a-z]?)\b")


@dataclass(frozen=True)
class Lesson:
    path: str
    act: str
    number: str          # "05b"
    order: int           # position in the whole course


@dataclass
class Graph:
    lessons: dict[str, Lesson] = field(default_factory=dict)          # rel path -> Lesson
    act_order: dict[str, int] = field(default_factory=dict)
    introduces: dict[str, str] = field(default_factory=dict)          # tool -> rel path
    intro_order: dict[str, int] = field(default_factory=dict)         # tool -> order (-1 = lab)
    unresolved: list[tuple[str, str, str]] = field(default_factory=list)  # tool, act, lesson
    uses: dict[str, set[str]] = field(default_factory=dict)           # tool -> {rel path}
    cites: dict[str, set[str]] = field(default_factory=dict)          # rel path -> {rel path}

    def order_of(self, rel_path: str) -> int | None:
        lesson = self.lessons.get(rel_path)
        return lesson.order if lesson else None


def act_dir_for_label(label: str) -> str | None:
    """`Act IV` -> `act-4-…`, for any act that exists on disk."""
    m = ACT_LABEL_RE.match(label or "")
    if not m:
        return None
    for act in reading_order():
        if act.startswith("act-") and roman(int(act.split("-")[1])) == m.group(1):
            return act
    return None


def _lesson_prefix(label: str) -> str | None:
    m = LESSON_LABEL_RE.match(label or "")
    return f"{int(m.group(1)):02d}{m.group(2)}" if m else None


def lessons_in_order() -> dict[str, Lesson]:
    out: dict[str, Lesson] = {}
    order = 0
    for act in reading_order():
        act_dir = os.path.join(COURSE, act)
        for path in sorted(p for p in lesson_files() if os.path.dirname(p) == act_dir):
            out[rel(path)] = Lesson(path=rel(path), act=act,
                                    number=os.path.basename(path).split("-")[0], order=order)
            order += 1
    return out


@functools.lru_cache(maxsize=1)
def build() -> Graph:
    g = Graph()
    g.act_order = {act: i for i, act in enumerate(reading_order())}
    g.lessons = lessons_in_order()
    by_prefix = {(l.act, l.number): r for r, l in g.lessons.items()}

    if os.path.exists(CAPS_JSON):
        with open(CAPS_JSON, encoding="utf-8") as fh:
            caps = json.load(fh)
        for tool, spec in caps.items():
            best = None
            for entry in spec.get("course") or []:
                # A citation with no act is lab setup: the reader has the tool before lesson one.
                if not entry.get("act", "").strip():
                    best = (-1, PRE_COURSE)
                    break
                act = act_dir_for_label(entry.get("act", ""))
                pre = _lesson_prefix(entry.get("lesson", ""))
                if not act or not pre:
                    continue
                target = by_prefix.get((act, pre))
                if target is None:
                    g.unresolved.append((tool, entry.get("act", ""), entry.get("lesson", "")))
                    continue
                o = g.lessons[target].order
                if best is None or o < best[0]:
                    best = (o, target)
            if best:
                g.introduces[tool] = best[1]
                g.intro_order[tool] = best[0]

    for tool in g.introduces:
        pattern = re.compile(r"(?:^|[\s|;&(`$])" + re.escape(tool) + r"(?=[\s|;&)`]|$)",
                             re.MULTILINE)
        for r in g.lessons:
            if pattern.search(commands_only(read(os.path.join(REPO, r)))):
                g.uses.setdefault(tool, set()).add(r)

    for r in g.lessons:
        src = os.path.join(REPO, r)
        targets = set()
        for t in LINK_RE.findall(strip_code(read(src))):
            t = t.strip().split("#")[0]
            if not t or t.startswith(("http", "mailto")):
                continue
            targets.add(rel(os.path.normpath(os.path.join(os.path.dirname(src), t))))
        g.cites[r] = targets
    return g


def coverage() -> dict[str, int]:
    g = build()
    return {"lessons": len(g.lessons),
            "tools with an introduction": len(g.introduces),
            "tools used in a lesson": len(g.uses),
            "unresolved tool citations": len(g.unresolved)}
