"""Three renderings of the same findings: terminal, JSON, and SARIF 2.1.0.

SARIF is what GitHub code scanning and editor extensions read, so a finding with a path appears
on the right line of the right file in a pull request.
"""
from __future__ import annotations
import json
from typing import Sequence

from . import __version__
from .model import FAIL, Finding, Invariant

TOOL_NAME = "hops pedagogy harness"
INFO_URI = "https://github.com/lohiarahul/hops"


def _where(f: Finding) -> str:
    if not f.path:
        return ""
    return f"{f.path}:{f.line}: " if f.line else f"{f.path}: "


def human(findings: Sequence[Finding], *, scope: str,
          deferred: Sequence[Invariant] = (), verbose: bool = False) -> str:
    fails = [f for f in findings if f.severity == FAIL]
    warns = [f for f in findings if f.severity != FAIL]
    out = [f"  ✗ FAIL  [{f.invariant}] {_where(f)}{f.message}" for f in fails]
    out += [f"  ⚠ warn  [{f.invariant}] {_where(f)}{f.message}" for f in warns]
    if deferred:
        note = f"  … {len(deferred)} repo-wide invariant(s) deferred (run with no file args)"
        if verbose:
            note += ":\n    " + ", ".join(i.id for i in deferred)
        out.append(note)
    if not findings:
        out.append(f"✓ every invariant holds ({scope})")
    else:
        out.append(f"\n{len(fails)} failure(s), {len(warns)} warning(s) over {scope}")
    return "\n".join(out)


def as_json(findings: Sequence[Finding], *, scope: str) -> str:
    return json.dumps({
        "scope": scope,
        "failures": sum(1 for f in findings if f.severity == FAIL),
        "warnings": sum(1 for f in findings if f.severity != FAIL),
        "findings": [{"invariant": f.invariant, "severity": f.severity, "message": f.message,
                      "path": f.path, "line": f.line} for f in findings],
    }, indent=2)


def sarif(findings: Sequence[Finding], invariants: Sequence[Invariant]) -> str:
    """Rules carry each invariant's rationale, so a PR annotation gives the reason, not only the
    violation."""
    rules = [{
        "id": inv.id,
        "shortDescription": {"text": inv.id.replace(".", " — ").replace("-", " ")},
        "fullDescription": {"text": inv.rationale},
        "defaultConfiguration": {"level": "error" if inv.severity == FAIL else "warning"},
        "properties": {"scope": inv.scope, "tags": list(inv.tags)},
    } for inv in invariants]
    results = []
    for f in findings:
        result = {"ruleId": f.invariant,
                  "level": "error" if f.severity == FAIL else "warning",
                  "message": {"text": f.message}}
        if f.path:
            result["locations"] = [{"physicalLocation": {
                "artifactLocation": {"uri": f.path},
                "region": {"startLine": f.line or 1}}}]
        results.append(result)
    return json.dumps({
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{"tool": {"driver": {"name": TOOL_NAME, "version": __version__,
                                      "informationUri": INFO_URI, "rules": rules}},
                  "results": results}],
    }, indent=2)
