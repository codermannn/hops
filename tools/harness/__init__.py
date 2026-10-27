"""The hops pedagogy harness.

Executable rules that guard the course's teaching method the way unit tests guard behaviour:
**deterministic gates for objective invariants** (this package) and **agentic judges for
interpretation** (running each lesson's commands in the lab, and
the reader's own read-through). Whether a passage keeps the reader's drive alive is judgement; a regex that
pretends otherwise fails on the best writing in the repo.

    paths.py        every path, defined once (HARNESS_ROOT overrides the root)
    model.py        Finding, Invariant, closed vocabularies, reading order
    exceptions.py   every declared exception, with its reason
    corpus.py       cached file access; fenced blocks vs inline spans
    parsing.py      shared table parsers
    graph.py        tools: where each is introduced and used
    curriculum.py   concepts and lessons, built and planned: what is taught where
    registry.py     the runner (fails closed)
    report.py       human / JSON / SARIF 2.1.0
    cli.py          one entry point
    invariants/     one module per concern, registered in invariants/__init__.py
    tests/          python3 -m unittest discover -s tools/harness/tests
"""
from .model import FAIL, WARN, Finding, Invariant       # noqa: F401
from .registry import REGISTRY                          # noqa: F401

__version__ = "3.0.0"
