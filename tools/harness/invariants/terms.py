"""Terms: an acronym must be spelled out before the reader is made to lean on it.

The reader is new to Kubernetes and does not carry earlier lessons between sittings, so a bare `VIP`,
`CNI` or `SNI` is a wall of its own. An acronym counts as defined when this lesson, or any lesson
earlier in reading order, spells it out — `Name (ACR)`, `ACR (name)` — or sets it in bold at its
first use. Prose only: fenced blocks and inline code are how a command names things, not how a
sentence uses a word.

`KNOWN` is the set the reader brings from a developer's day job, plus all-caps words that are not
acronyms at all. Everything else is checked. The count feeds the lesson ratchet
(`lesson.py`), so older lessons are frozen in `baseline.tsv` and may only improve.
"""
from __future__ import annotations
import functools, os, re

from ..corpus import lesson_files, read, strip_code
from ..model import reading_order
from ..paths import COURSE

KNOWN = frozenset("""
    API IP TCP UDP HTTP HTTPS DNS URL URI JSON YAML XML HTML CSS CPU RAM GPU VM CLI GUI CI CD SSH
    LAN WAN ISP MB KB GB TB MHZ ASCII UTF OS USB PDF ID UI UX SQL TLS DB
    GET POST PUT PATCH DELETE HEAD LISTEN CLOSE AND OR NOT TODO NOTE WARNING OK README
""".split())

ACRONYM_RE = re.compile(r"(?<![\w`/.\-])([A-Z][A-Z0-9]{1,5})s?(?![\w`/\-]|\.\w)")
ROMAN_RE = re.compile(r"^[IVXLCDM]+$")
TARGET_RE = re.compile(r"\]\([^)]*\)|https?://\S+")


def _spelled_out(text: str, a: str) -> bool:
    return re.search(rf"\b{a}\s*\(|\({a}s?[)\s,]|\*\*{a}\*\*|\*{a}\*", text) is not None


def _order_key(path: str) -> tuple[int, str]:
    act = os.path.relpath(path, COURSE).split(os.sep)[0]
    order = reading_order()
    return (order.index(act) if act in order else len(order), os.path.basename(path))


def _used(text: str) -> set[str]:
    return {a for a in ACRONYM_RE.findall(TARGET_RE.sub("]", text)) if a not in KNOWN and not ROMAN_RE.match(a)}


@functools.lru_cache(maxsize=None)
def _before(path: str) -> frozenset[str]:
    """Acronyms already spelled out by the lessons that come before `path`."""
    defined: set[str] = set()
    for f in sorted(lesson_files(), key=_order_key):
        if f == path:
            break
        text = strip_code(read(f))
        defined |= {a for a in _used(text) if _spelled_out(text, a)}
    return frozenset(defined)


def undefined_acronyms(path: str) -> list[str]:
    """Acronyms this lesson uses that neither it nor an earlier lesson spells out."""
    text = strip_code(read(path))
    known = _before(path)
    return [a for a in sorted(_used(text)) if a not in known and not _spelled_out(text, a)]
