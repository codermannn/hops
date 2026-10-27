"""The reference section: generated pages stay generated, and nothing in it points back at lessons.

`tools/reference_lib.py` renders the tool pages and cheat sheets from `data/reference.json`; these
checks fail the build when a page is hand-edited, a command was never verified in the lab, or a
reference page grew a link into the course (a reference has to stand alone after the course).
"""
from __future__ import annotations
import os, re

from ..corpus import read
from ..model import FAIL, WARN, reporter
from ..paths import REPO, TOOLS, rel

_fresh = reporter("reference.pages-fresh", FAIL)
_verified = reporter("reference.commands-verified", FAIL)
_links = reporter("reference.no-course-links", FAIL)
_budget = reporter("reference.page-budget", WARN)

LINK = re.compile(r"\]\(([^)\s]+)\)")


def _lib():
    """The generator's library, or None when this tree has no reference data (a synthetic course)."""
    import sys
    if not os.path.exists(os.path.join(REPO, "data", "reference.json")):
        return None
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    import reference_lib
    return reference_lib


def check_pages_fresh(_files):
    lib = _lib()
    if lib is None:
        return []
    data, caps = lib.load()
    want = lib.render_all(data, caps)
    issues = []
    for name, text in want.items():
        path = os.path.join(lib.OUT, name)
        if not os.path.exists(path) or read(path) != text:
            issues.append(_fresh(f"reference/{name} does not match data/reference.json — "
                                 f"run tools/gen_reference.py", path=f"reference/{name}"))
    for d in ("tools", "cheatsheets"):
        base = os.path.join(lib.OUT, d)
        for name in sorted(os.listdir(base)) if os.path.isdir(base) else []:
            if name.endswith(".md") and f"{d}/{name}" not in want:
                issues.append(_fresh(f"reference/{d}/{name} has no entry in data/reference.json",
                                     path=f"reference/{d}/{name}"))
    return issues


def check_commands_verified(_files):
    lib = _lib()
    if lib is None:
        return []
    data, caps = lib.load()
    return [_verified(p, path=rel(lib.DATA)) for p in lib.validate(data, caps)]


def check_no_course_links(_files):
    lib = _lib()
    if lib is None:
        return []
    issues = []
    for dirpath, _dirs, names in os.walk(lib.OUT):
        for name in names:
            if not name.endswith(".md"):
                continue
            path = os.path.join(dirpath, name)
            for target in LINK.findall(read(path)):
                if re.match(r"^([a-z]+:|#)", target):
                    continue
                resolved = os.path.normpath(os.path.join(dirpath, target.split("#")[0]))
                if not resolved.startswith(lib.OUT + os.sep):
                    issues.append(_links(f"links outside the reference ({target}) — a reference "
                                         f"page must stand alone", path=rel(path)))
    return issues


def check_page_budget(_files):
    lib = _lib()
    if lib is None:
        return []
    issues = []
    tools_dir = os.path.join(lib.OUT, "tools")
    for name in sorted(os.listdir(tools_dir)) if os.path.isdir(tools_dir) else []:
        if name == "index.md" or not name.endswith(".md"):
            continue
        words = lib.prose_words(read(os.path.join(tools_dir, name)))
        if words > lib.PAGE_WORD_BUDGET:
            issues.append(_budget(f"{words} words of prose (budget {lib.PAGE_WORD_BUDGET}) — "
                                  f"cut it, a reference page is read mid-incident",
                                  path=f"reference/tools/{name}"))
    return issues
