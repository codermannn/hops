#!/usr/bin/env python3
"""gen_reference.py — write the generated pages of the reference section.

    python3 gen_reference.py           # write reference/tools/*.md and reference/cheatsheets/*.md
    python3 gen_reference.py --check   # exit 1 if any generated page is stale (for CI)

Never hand-edit a generated page. Edit `data/reference.json` and re-run. Pages for tools that have
been dropped from the data are deleted, so the directory always matches the data.
"""
from __future__ import annotations
import os, sys

import reference_lib as lib

GENERATED_DIRS = ("tools", "cheatsheets")


def main() -> int:
    data, caps = lib.load()
    problems = lib.validate(data, caps)
    if problems:
        print("\n".join(f"  ✗ {p}" for p in problems))
        return 1
    want = lib.render_all(data, caps)
    stale, written = [], 0
    for rel, text in want.items():
        path = os.path.join(lib.OUT, rel)
        have = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if have != text:
            stale.append(rel)
            if "--check" not in sys.argv:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
                written += 1
    orphans = []
    for d in GENERATED_DIRS:
        base = os.path.join(lib.OUT, d)
        if os.path.isdir(base):
            for name in os.listdir(base):
                rel = f"{d}/{name}"
                if name.endswith(".md") and rel not in want:
                    orphans.append(rel)
                    if "--check" not in sys.argv:
                        os.remove(os.path.join(base, name))
    if "--check" in sys.argv:
        for r in stale + orphans:
            print(f"  ✗ stale: reference/{r}")
        return 1 if (stale or orphans) else 0
    print(f"reference: {len(data['tools'])} tool pages, {len(data['sheets'])} cheat sheets "
          f"({written} written, {len(orphans)} orphans removed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
