"""The vocabularies, the one shape a finding takes, and the course's reading order.

* **Closed vocabularies.** `INTERFACES`, `MODES`, `STANDING_LEVELS` and `SWAP_KINDS` are finite
  on purpose: a value outside the set is the bug, not a new category.
* **One finding shape.** Every invariant returns `Finding`s carrying a path (and a line where one
  exists), so the same result renders in a terminal, as JSON, or as SARIF on a pull request.
* **Order is derived, not listed.** Acts are found on disk (`act-<n>-<slug>`) and sorted by `n`,
  so a new act is checked the moment its directory exists.
"""
from __future__ import annotations
import os, re
from dataclasses import dataclass, field
from typing import Callable, Iterable, Sequence

from .paths import COURSE

FAIL = "fail"
WARN = "warn"
SEVERITIES = (FAIL, WARN)

# Scope says what an invariant needs in order to mean anything. A scoped run (the save hook,
# one file) runs FILE invariants and reports the REPO_WIDE ones it deferred.
FILE = "file"
REPO_WIDE = "repo"
SCOPES = (FILE, REPO_WIDE)

ACT_RE = re.compile(r"^act-(\d+)-[a-z0-9-]+$")


def act_dirs() -> list[str]:
    """Every act directory, in reading order."""
    if not os.path.isdir(COURSE):
        return []
    acts = [d for d in os.listdir(COURSE)
            if ACT_RE.match(d) and os.path.isdir(os.path.join(COURSE, d))]
    return sorted(acts, key=lambda d: int(ACT_RE.match(d).group(1)))


def reading_order() -> list[str]:
    """Orientation first, then the acts by number."""
    return ["00-orientation"] + act_dirs()


def roman(n: int) -> str:
    out = ""
    for value, numeral in ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= value:
            out += numeral
            n -= value
    return out


PREDICTION_MARKERS = ["predict first", "predict —", "predict:", "predict, then"]
MILESTONE_MARKERS = ["you can now", "where you are now", "where this leaves",
                     "you understand this when"]
FORWARD_MARKERS = ["next:", "→"]
MILESTONE_MAX_WORDS = 100

INTERFACES = {"netlink", "procfs", "socket", "packet", "probe", "nsapi", "httpapi", "local"}
MODES = {"read-only", "mutate", "live"}
STANDING_LEVELS = {"default", "superseded", "emerging"}
SWAP_KINDS = {"rename", "reflag", "rewrite"}
EMERGING_YEARS = 5
MAX_KEYS = 4

EXCLUDED_DIRS = ("site/node_modules", "site/dist", "site/src/content/docs", "node_modules")


@dataclass(frozen=True)
class Finding:
    """One violation, placeable in a file so an editor or GitHub can render it inline."""
    invariant: str
    severity: str
    message: str
    path: str | None = None
    line: int | None = None

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError(f"{self.severity!r} is not one of {SEVERITIES}")


Check = Callable[[Sequence[str]], Iterable[Finding]]


@dataclass(frozen=True)
class Invariant:
    """A fitness function plus the metadata that makes it schedulable and explainable.

    `rationale` is required: a rule whose reason nobody can state is a rule the next author deletes.
    """
    id: str
    fn: Check
    severity: str = FAIL
    scope: str = REPO_WIDE
    rationale: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError(f"{self.id}: bad severity {self.severity!r}")
        if self.scope not in SCOPES:
            raise ValueError(f"{self.id}: bad scope {self.scope!r}")
        if len(self.rationale.strip()) < 20:
            raise ValueError(f"{self.id}: every invariant needs a rationale")


def reporter(invariant: str, severity: str, *, path: str | None = None
             ) -> Callable[..., Finding]:
    """`fail = reporter("links.resolve", FAIL)` → `fail("message", path=..., line=...)`.

    `path` is the default location for findings that do not name a more specific one.
    """
    default = path

    def make(message: str, *, path: str | None = None, line: int | None = None) -> Finding:
        return Finding(invariant=invariant, severity=severity, message=message,
                       path=path or default, line=line)
    return make
