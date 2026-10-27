"""Link integrity: every relative link resolves. Applies to the reference wing as hard as to a
lesson, because every "taught in" citation there is a link into a lesson."""
from __future__ import annotations
import os

from ..corpus import LINK_RE, read, strip_code
from ..model import FAIL, Finding, reporter
from ..paths import rel

fail = reporter("links.resolve", FAIL)


def check_links(files) -> list[Finding]:
    out = []
    for f in files:
        d = os.path.dirname(f)
        prose = strip_code(read(f))
        for t in LINK_RE.findall(prose):
            t = t.strip()
            if t.startswith(("http", "#", "mailto")):
                continue
            target = t.split("#")[0]
            if target and not os.path.exists(os.path.join(d, target)):
                line = next((i for i, l in enumerate(read(f).split("\n"), 1)
                             if f"]({t})" in l), None)
                out.append(fail(f"broken link -> {t}", path=rel(f), line=line))
    return out
