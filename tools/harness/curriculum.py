"""The curriculum graph: concepts, the lessons that introduce them, and what planned work needs.

Source: `data/curriculum.json`. Every concept names the lesson that introduces it (built, or a
key under `planned`). Planned lessons and capstone phases name what they teach and need. Position
is (act number, lesson number), so a planned `08d` sits after a built `08c`, and a capstone phase
sits after the last lesson of the act it follows.

Coverage is partial by design and reported, not implied: Act V's New words lines, plus everything
a planned lesson or capstone phase depends on.
"""
from __future__ import annotations
import functools, json, os, re
from dataclasses import dataclass

from .corpus import read
from .paths import COURSE, CURRICULUM_JSON

ID_RE = re.compile(r"^[a-z0-9][a-z0-9.-]*$")
PATH_RE = re.compile(r"^(?:00-orientation|act-(\d+)-[a-z0-9-]+)/(\d\d[a-z]?)-[a-z0-9-]+\.md$")
NEW_WORDS_RE = re.compile(r"^\*\*New words:?\*\*:?(.*)$", re.MULTILINE)
AFTER_ACT = "~"   # sorts after every lesson number


@dataclass(frozen=True)
class Data:
    concepts: dict
    planned: dict
    capstone: dict


@functools.lru_cache(maxsize=1)
def load() -> Data | None:
    if not os.path.exists(CURRICULUM_JSON):
        return None
    with open(CURRICULUM_JSON, encoding="utf-8") as fh:
        raw = json.load(fh)
    return Data(raw.get("concepts", {}), raw.get("planned", {}), raw.get("capstone", {}))


def position(lesson: str) -> tuple[int, str] | None:
    """(act number, lesson number) for a course-relative lesson path; None if malformed."""
    m = PATH_RE.match(lesson)
    if not m:
        return None
    return (int(m.group(1)) if m.group(1) else 0, m.group(2))


def act_end(act_dir: str) -> tuple[int, str]:
    return (int(act_dir.split("-")[1]), AFTER_ACT)


def built(lesson: str) -> bool:
    return os.path.exists(os.path.join(COURSE, lesson))


def normalise(term: str) -> str:
    term = term.split(". ")[0]
    term = re.sub(r"\([^)]*\)", "", term)
    return re.sub(r"\s+", " ", term.replace("`", "")).strip().lower()


def new_words(lesson_path: str) -> list[tuple[str, int]] | None:
    """The New words terms of a built lesson as (normalised term, line); None if no line, [] for
    'none'."""
    text = read(lesson_path)
    m = NEW_WORDS_RE.search(text)
    if not m:
        return None
    body = m.group(1).strip()
    if body.lower().startswith("none"):
        return []
    line = text[:m.start()].count("\n") + 1
    return [(normalise(t), line) for t in body.split("·") if normalise(t)]


def by_term(data: Data) -> dict[str, str]:
    """Normalised name or alias -> concept id."""
    out: dict[str, str] = {}
    for cid, c in data.concepts.items():
        for name in [c.get("name", "")] + list(c.get("aliases", [])):
            out[normalise(name)] = cid
    return out


def where(data: Data, cid: str) -> str:
    c = data.concepts.get(cid, {})
    lesson = c.get("introduced", "")
    return lesson + ("" if built(lesson) else " (planned)")


def coverage() -> dict[str, int]:
    data = load()
    if data is None:
        return {"curriculum concepts": 0}
    intro = [c.get("introduced", "") for c in data.concepts.values()]
    return {"curriculum concepts": len(data.concepts),
            "  introduced in a built lesson": sum(1 for l in intro if built(l)),
            "  introduced in a planned lesson": sum(1 for l in intro if not built(l)),
            "planned lessons": len(data.planned),
            "capstone phases": len(data.capstone)}
