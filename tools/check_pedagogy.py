#!/usr/bin/env python3
"""Entry point kept under its old name for existing callers; the harness is `tools/harness/`.

    python3 tools/check_pedagogy.py [--strict] [file.md ...]
    cd tools && python3 -m harness --help
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from harness.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
