"""One entry point.

    python3 -m harness                       # every invariant, whole repo
    python3 -m harness <file.md> ...         # scoped: file invariants; deferred ones named
    python3 -m harness --strict              # warnings fail too (what CI runs)
    python3 -m harness --list                # the rule table, with rationales
    python3 -m harness --only river.no-uphill-tool
    python3 -m harness --format sarif > harness.sarif
    python3 -m harness --graph               # what the tool graph and the curriculum know
    python3 -m harness --tighten-baseline    # lock in fixes: the ratchet only goes down

Exit codes: 0 clean, 1 findings that fail, 2 bad usage.
"""
from __future__ import annotations
import argparse, os, sys

from . import report
from .corpus import all_md
from .model import FAIL
from .registry import REGISTRY
from . import invariants  # noqa: F401  — importing registers the table


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="harness", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*", help="restrict to these files (scoped run)")
    ap.add_argument("--format", choices=("human", "json", "sarif"), default="human")
    ap.add_argument("--only", action="append", help="run only this invariant id (repeatable)")
    ap.add_argument("--strict", action="store_true", help="exit non-zero on warnings too")
    ap.add_argument("--warn-only", action="store_true", help="never exit non-zero")
    ap.add_argument("--list", action="store_true", help="list invariants and exit")
    ap.add_argument("--graph", action="store_true", help="print graph coverage and exit")
    ap.add_argument("-v", "--verbose", action="store_true", help="name deferred invariants")
    ap.add_argument("--tighten-baseline", action="store_true",
                    help="lower the ratchet's baseline to today's counts, then exit")
    ap.add_argument("--adopt-baseline", action="store_true",
                    help="record today's counts even where they rise (only when adopting a new rule)")
    args = ap.parse_args(argv)

    if args.tighten_baseline or args.adopt_baseline:
        from . import ratchet
        from .invariants.lesson import measure_all
        lowered, raised = ratchet.tighten(measure_all(all_md()), allow_increase=args.adopt_baseline)
        print(f"baseline: {lowered} entr{'y' if lowered == 1 else 'ies'} lowered, {raised} raised")
        return 0

    if args.list:
        for inv in REGISTRY.all():
            print(f"{inv.severity:<5} {inv.scope:<5} {inv.id}")
            print(f"                 {inv.rationale}")
        print(f"\n{len(REGISTRY)} invariants")
        return 0

    if args.graph:
        from .graph import coverage
        from .curriculum import coverage as curriculum_coverage
        for k, v in {**coverage(), **curriculum_coverage()}.items():
            print(f"  {k:<32} {v}")
        return 0

    md = [os.path.abspath(f) for f in args.files if f.endswith(".md")]
    scoped = bool(md)
    files = md if scoped else list(all_md())
    try:
        to_run, deferred = REGISTRY.select(scoped=scoped, only=args.only)
    except KeyError as e:
        print(f"harness: {e.args[0]}", file=sys.stderr)
        return 2
    findings = REGISTRY.run(to_run, files)

    scope = f"{len(files)} file(s)" if scoped else "whole repo"
    if args.format == "json":
        print(report.as_json(findings, scope=scope))
    elif args.format == "sarif":
        print(report.sarif(findings, REGISTRY.all()))
    else:
        print(report.human(findings, scope=scope, deferred=deferred, verbose=args.verbose))

    if args.warn_only:
        return 0
    failed = any(f.severity == FAIL or args.strict for f in findings)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
