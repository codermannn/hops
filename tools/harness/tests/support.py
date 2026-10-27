"""Shared helpers: run the harness as a subprocess against a synthetic course or a sandbox copy.

A subprocess per run keeps every test hermetic — the harness caches the corpus per process, and
`HARNESS_ROOT` is read at import.
"""
from __future__ import annotations
import json, os, shutil, subprocess, sys, tempfile, textwrap

TOOLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REPO = os.path.dirname(TOOLS)
COPY_IGNORE = shutil.ignore_patterns(".git", "node_modules", "dist", ".astro", "_previews",
                                     "__pycache__", "*.pdf", "*.zip")

LESSON = textwrap.dedent("""\
    # A lesson

    The wall: something the reader cannot yet do.

    > **Predict first —** what happens when you run it?

    ```bash
    # [mac]
    echo hello
    ```

    > **Check yourself —** why did it print that?

    > **You understand this when you can** say why it printed that.

    **New words:** widget

    **Where you are now** — you can print a word. What prints two?

    ---

    ← Prev · Next: **[the act](README.md)** →
    """)

CURRICULUM = {"schema": 1, "concepts": {
    "widget": {"name": "widget", "introduced": "act-01-demo/01-first.md"}},
    "planned": {}, "capstone": {}}


def run(root: str | None, *args: str, cwd: str | None = None) -> tuple[int, dict]:
    """Run `python3 -m harness --format json ARGS`; return (exit code, parsed report)."""
    env = {k: v for k, v in os.environ.items() if k != "HARNESS_ROOT"}
    if root:
        env["HARNESS_ROOT"] = root
    r = subprocess.run([sys.executable, "-m", "harness", "--format", "json", *args],
                       cwd=cwd or TOOLS, env=env, capture_output=True, text=True)
    try:
        return r.returncode, json.loads(r.stdout)
    except json.JSONDecodeError:
        raise AssertionError(f"harness printed no JSON (exit {r.returncode}):\n{r.stdout}\n{r.stderr}")


def ids(report: dict) -> list[str]:
    return [f["invariant"] for f in report["findings"]]


class Course:
    """A synthetic course in a temp dir: one act, one valid lesson, a curriculum."""

    def __init__(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.root = self.dir.name
        act = os.path.join(self.root, "course", "act-01-demo")
        os.makedirs(act)
        for name in ("README.md", "test-yourself.md", "diagnose.md"):
            self.write(f"course/act-01-demo/{name}", f"# {name}\n")
        self.write("course/act-01-demo/01-first.md", LESSON)
        self.write("data/curriculum.json", json.dumps(CURRICULUM))

    def write(self, rel_path: str, text: str) -> str:
        path = os.path.join(self.root, rel_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def lesson(self, text: str, name: str = "01-first.md") -> str:
        return self.write(f"course/act-01-demo/{name}", text)

    def check(self, *paths: str) -> tuple[int, list[str], dict]:
        code, report = run(self.root, *(paths or [self.path("01-first.md")]))
        return code, ids(report), report

    def path(self, name: str) -> str:
        return os.path.join(self.root, "course", "act-01-demo", name)

    def close(self) -> None:
        self.dir.cleanup()


class Sandbox:
    """A copy of the real repo, for mutating and checking repo-wide invariants."""

    def __init__(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.dir.name, "repo")
        shutil.copytree(REPO, self.root, symlinks=True, ignore=COPY_IGNORE)

    def read(self, rel_path: str) -> str:
        with open(os.path.join(self.root, rel_path), encoding="utf-8") as fh:
            return fh.read()

    def write(self, rel_path: str, text: str) -> None:
        path = os.path.join(self.root, rel_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def remove(self, rel_path: str) -> None:
        os.remove(os.path.join(self.root, rel_path))

    def count(self, invariant: str) -> int:
        _code, report = run(None, "--only", invariant, cwd=os.path.join(self.root, "tools"))
        return ids(report).count(invariant)

    def close(self) -> None:
        self.dir.cleanup()
