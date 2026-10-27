"""The invariant registry and runner.

Two contracts the runner enforces, so a broken check can never look like a passing one:

* **Fail closed.** An invariant that raises becomes a `harness.crash` failure naming the
  exception; it does not abort the run, and it does not pass.
* **Typed results.** Anything an invariant yields that is not a `Finding` becomes a
  `harness.contract` failure.
"""
from __future__ import annotations
import traceback
from typing import Sequence

from .model import FAIL, REPO_WIDE, Check, Finding, Invariant


class Registry:
    def __init__(self) -> None:
        self._invariants: dict[str, Invariant] = {}

    def register(self, id: str, fn: Check, *, severity: str = FAIL, scope: str = REPO_WIDE,
                 rationale: str = "", tags: tuple[str, ...] = ()) -> None:
        if id in self._invariants:
            raise ValueError(f"duplicate invariant id: {id}")
        self._invariants[id] = Invariant(id=id, fn=fn, severity=severity, scope=scope,
                                        rationale=rationale, tags=tags)

    def __len__(self) -> int:
        return len(self._invariants)

    def ids(self) -> set[str]:
        return set(self._invariants)

    def all(self) -> list[Invariant]:
        return sorted(self._invariants.values(), key=lambda i: (i.severity != FAIL, i.id))

    def get(self, id: str) -> Invariant | None:
        return self._invariants.get(id)

    def select(self, *, scoped: bool, only: list[str] | None = None
               ) -> tuple[list[Invariant], list[Invariant]]:
        """Return (to_run, deferred). A scoped run defers repo-wide invariants and says so."""
        if only:
            unknown = sorted(set(only) - self.ids())
            if unknown:
                raise KeyError(f"unknown invariant id(s): {', '.join(unknown)}")
        run, deferred = [], []
        for inv in self.all():
            if only and inv.id not in only:
                continue
            (deferred if scoped and inv.scope == REPO_WIDE else run).append(inv)
        return run, deferred

    def run(self, invariants: Sequence[Invariant], files: Sequence[str]) -> list[Finding]:
        findings: list[Finding] = []
        for inv in invariants:
            try:
                results = list(inv.fn(files) or [])
            except Exception as exc:
                where = traceback.extract_tb(exc.__traceback__)[-1]
                findings.append(Finding(
                    invariant="harness.crash", severity=FAIL,
                    message=(f"{inv.id} raised {type(exc).__name__}: {exc} "
                             f"(at {where.filename.rsplit('/', 1)[-1]}:{where.lineno}) — "
                             f"a check that cannot run must not pass")))
                continue
            for item in results:
                if isinstance(item, Finding):
                    findings.append(item)
                else:
                    findings.append(Finding(
                        invariant="harness.contract", severity=FAIL,
                        message=f"{inv.id} returned {type(item).__name__}, not a Finding"))
        return sorted(findings, key=lambda f: (f.severity != FAIL, f.invariant,
                                               f.path or "", f.line or 0, f.message))


REGISTRY = Registry()
