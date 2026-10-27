#!/usr/bin/env python3
"""Regenerate docs/curriculum.md from data/curriculum.json.

    python3 tools/gen_curriculum.py
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from harness.curriculum_page import PAGE, render  # noqa: E402

if __name__ == "__main__":
    with open(PAGE, "w", encoding="utf-8") as fh:
        fh.write(render())
    print(f"wrote {os.path.relpath(PAGE)}")
