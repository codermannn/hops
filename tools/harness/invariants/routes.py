"""Routes: the step→file map in `data/routes.json`, checked rather than trusted.

Three silent failures: a glob that stopped matching, a `reorder` route whose steps no longer
partition the course, and a page whose printed figures drifted from what the globs compute.
The arithmetic lives in `tools/routes_lib.py`.
"""
from __future__ import annotations
import sys

from ..model import WARN, Finding, reporter
from ..paths import ROUTES_JSON, TOOLS, rel


def _routes():
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    import routes_lib   # failures surface as harness.crash, never as a pass
    return routes_lib, routes_lib.load()


def check_step_globs_resolve(_files=None) -> list[Finding]:
    rl, routes = _routes()
    warn = reporter("routes.step-globs-resolve", WARN, path=rel(ROUTES_JSON))
    return [warn(p) for p in rl.check_globs_resolve(routes)]


def check_reorder_covers_course(_files=None) -> list[Finding]:
    rl, routes = _routes()
    warn = reporter("routes.reorder-covers-course", WARN, path=rel(ROUTES_JSON))
    return [warn(p) for p in rl.check_reorder_coverage(routes)]


def check_published_figures(_files=None) -> list[Finding]:
    rl, routes = _routes()
    warn = reporter("routes.published-figures", WARN, path=rel(ROUTES_JSON))
    return [warn(p) for p in rl.check_published_figures(routes)]
