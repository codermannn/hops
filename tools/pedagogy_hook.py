#!/usr/bin/env python3
"""PostToolUse hook: check a course Markdown file the moment it is written.

Claude Code sends the tool call as JSON on stdin. If the edited file is course Markdown, this runs
the harness on that one file. On failure it prints the findings to stderr and exits 2, which is
the exit code Claude Code feeds back to the agent; any other outcome exits 0 so a hook problem
never blocks work. The hook is wired in .claude/settings.json.
"""
import json, os, subprocess, sys

COURSE_FILES = ("course", "README.md", "docs/journey-map.md", "docs/lesson-index.md")


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    ti = payload.get("tool_input", {}) or {}
    path = ti.get("file_path") or ti.get("path") or ""
    if not path.endswith(".md") or not any(c in path for c in COURSE_FILES):
        return 0
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        r = subprocess.run([sys.executable, "-m", "harness", os.path.abspath(path)],
                           cwd=here, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        print("pedagogy hook: the harness timed out on this file", file=sys.stderr)
        return 0
    if r.returncode == 1:
        print((r.stdout + r.stderr).strip(), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
