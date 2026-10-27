"""Every path the harness reads, defined once.

`HARNESS_ROOT` overrides the repo root, which is how the tests run the harness against a sandbox
copy or a synthetic course. `budget.declared-path-exists` asserts every upper-case path here
exists, so a moved file fails the run instead of silently disabling the checks that read it.
"""
from __future__ import annotations
import os

HARNESS = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HARNESS)
REPO = os.path.abspath(os.environ.get("HARNESS_ROOT") or os.path.dirname(TOOLS))

COURSE = os.path.join(REPO, "course")
REFERENCE = os.path.join(REPO, "reference")
DATA = os.path.join(REPO, "data")
ILLUSTRATIONS = os.path.join(REPO, "illustrations")

CAPS_JSON = os.path.join(DATA, "capabilities.json")
LAB_JSON = os.path.join(DATA, "lab-inventory.json")
CURRICULUM_JSON = os.path.join(DATA, "curriculum.json")
CURRICULUM_MD = os.path.join(REPO, "docs", "curriculum.md")
ROUTES_JSON = os.path.join(DATA, "routes.json")
PER_ACT_COMMANDS = os.path.join(REPO, "docs", "notes", "per-act-commands.md")
MANIFEST_MD = os.path.join(ILLUSTRATIONS, "MANIFEST.md")
JOURNEY_MAP = os.path.join(REPO, "docs", "journey-map.md")
LESSON_INDEX = os.path.join(REPO, "docs", "lesson-index.md")


def rel(p: str) -> str:
    return os.path.relpath(p, REPO)
