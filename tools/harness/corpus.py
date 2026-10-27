"""File access, cached, plus the Markdown helpers every invariant shares.

The corpus is read once per run. The one distinction everything else leans on: a **fenced block**
is an instruction the reader runs; an **inline span** is how a sentence names a tool. Only the
first is evidence the reader has been handed something.
"""
from __future__ import annotations
import functools, glob, os, re

from .model import EXCLUDED_DIRS
from .paths import COURSE, REPO, rel

LINK_RE = re.compile(r"\]\(([^)]+)\)")
LESSON_RE = re.compile(r"\d\d[a-z]?-")
FENCED_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`]*`")
FENCE_BLOCK_RE = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)
FENCE_OPEN_RE = re.compile(r"^```(\S*)\s*$")


@functools.lru_cache(maxsize=None)
def read(p: str) -> str:
    with open(p, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def strip_code(text: str) -> str:
    """Prose only: fenced blocks and inline spans removed."""
    return INLINE_CODE_RE.sub("", FENCED_RE.sub("", text))


def commands_only(text: str) -> str:
    """Only the fenced blocks — the things a reader actually runs."""
    return "\n".join(FENCE_BLOCK_RE.findall(text))


def fences(text: str) -> list[tuple[int, str, str]]:
    """Every fenced block as (opening line, info string, body)."""
    out, lines, i = [], text.split("\n"), 0
    while i < len(lines):
        m = FENCE_OPEN_RE.match(lines[i])
        if not m:
            i += 1
            continue
        start, info, body = i + 1, m.group(1), []
        i += 1
        while i < len(lines) and not lines[i].startswith("```"):
            body.append(lines[i])
            i += 1
        out.append((start, info, "\n".join(body)))
        i += 1
    return out


def tables(text: str) -> list[tuple[int, int]]:
    """Every Markdown table outside code, as (header line, column count)."""
    out, in_table = [], False
    in_code = False
    for n, line in enumerate(text.split("\n"), 1):
        if line.startswith("```"):
            in_code = not in_code
            continue
        st = line.strip()
        if in_code or not (st.startswith("|") and st.endswith("|")):
            in_table = False
            continue
        if not in_table:
            in_table = True
            out.append((n, len(st.strip("|").split("|"))))
    return out


def prose_words(text: str) -> int:
    return len(FENCED_RE.sub("", text).split())


def has(text: str, markers) -> bool:
    low = text.lower()
    return any(m in low for m in markers)


def is_lesson(path: str) -> bool:
    """A numbered teaching file inside the course. `exam-prep/` and `reference/` carry numbered
    Markdown that is deliberately not a lesson."""
    if not LESSON_RE.match(os.path.basename(path)):
        return False
    return not os.path.relpath(os.path.abspath(path), COURSE).startswith(os.pardir)


@functools.lru_cache(maxsize=1)
def all_md() -> tuple[str, ...]:
    files = glob.glob(os.path.join(REPO, "**", "*.md"), recursive=True)
    return tuple(sorted(f for f in files if not rel(f).startswith(EXCLUDED_DIRS)))


@functools.lru_cache(maxsize=1)
def lesson_files() -> tuple[str, ...]:
    out = [f for f in glob.glob(os.path.join(COURSE, "*", "*.md"))
           if LESSON_RE.match(os.path.basename(f))]
    return tuple(sorted(out))


def line_of(path: str, needle: str) -> int | None:
    """The 1-indexed line a substring first appears on."""
    for i, line in enumerate(read(path).split("\n"), 1):
        if needle in line:
            return i
    return None
