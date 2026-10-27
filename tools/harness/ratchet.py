"""The ratchet: existing violations are recorded, new ones fail, and the record only goes down.

`baseline.tsv` holds one line per (file, rule) with the number of violations that file is allowed
today. A count above its baseline fails. A count below it is a warning to tighten the baseline
(`python3 -m harness --tighten-baseline`), so a fix is locked in rather than quietly reusable. A
file with no line is allowed zero: every new lesson starts compliant.

TSV rather than JSON, one line per pair, so two edits to different lessons never conflict.
"""
from __future__ import annotations
import os

from .paths import REPO

BASELINE_TSV = os.path.join(REPO, "tools", "harness", "baseline.tsv")
HEADER = "# path\trule\tallowed — generated; lower it with --tighten-baseline, never raise it by hand\n"


def load() -> dict[tuple[str, str], int]:
    if not os.path.exists(BASELINE_TSV):
        return {}
    out = {}
    with open(BASELINE_TSV, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip() or line.startswith("#"):
                continue
            path, rule, allowed = line.rstrip("\n").split("\t")
            out[(path, rule)] = int(allowed)
    return out


def save(entries: dict[tuple[str, str], int]) -> None:
    with open(BASELINE_TSV, "w", encoding="utf-8") as fh:
        fh.write(HEADER)
        for (path, rule), n in sorted(entries.items()):
            if n > 0:
                fh.write(f"{path}\t{rule}\t{n}\n")


def tighten(measured: dict[tuple[str, str], int], *, allow_increase: bool = False
            ) -> tuple[int, int]:
    """Lower every baseline to what is measured. Returns (lowered, raised).

    Raising is refused unless `allow_increase`, which exists for adopting a new rule onto an
    existing course — the one time a baseline is legitimately created rather than shrunk.
    """
    current = load()
    lowered = raised = 0
    new = dict(current)
    for key in set(current) | set(measured):
        have, now = current.get(key, 0), measured.get(key, 0)
        if now < have:
            new[key] = now
            lowered += 1
        elif now > have and allow_increase:
            new[key] = now
            raised += 1
    save(new)
    return lowered, raised
