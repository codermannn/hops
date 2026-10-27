"""Repo-wide rules, each against a sandbox copy of the real repo.

Every mutation finds its own target in today's content rather than a hard-coded string, asserts
that it changed something, and asserts the rule reports *more* findings than before — so a rule
that was already firing cannot pass for one that still works.
"""
from __future__ import annotations
import json, os, re, unittest

from support import Sandbox

COVERS = set()


def first_lesson(sb: Sandbox) -> str:
    act = sorted(d for d in os.listdir(os.path.join(sb.root, "course"))
                 if d.startswith("act-01-"))[0]
    name = sorted(f for f in os.listdir(os.path.join(sb.root, "course", act))
                  if re.match(r"\d\d", f))[0]
    return f"course/{act}/{name}"


def edit_json(sb: Sandbox, rel_path: str, change) -> None:
    data = json.loads(sb.read(rel_path))
    change(data)
    sb.write(rel_path, json.dumps(data, indent=2))


def sub_once(sb: Sandbox, rel_path: str, pattern: str, repl: str) -> None:
    text = sb.read(rel_path)
    new, n = re.subn(pattern, repl, text, count=1, flags=re.MULTILINE)
    assert n == 1 and new != text, f"mutation matched nothing in {rel_path}: {pattern}"
    sb.write(rel_path, new)


def _orphan(sb):
    sb.write(os.path.dirname(first_lesson(sb)) + "/99-orphan.md", "# orphan\n")


def _cap_entry(sb):
    return sorted(json.loads(sb.read("data/capabilities.json")))[0]


def _late_tool(sb):
    """A roster tool whose every course citation is Act V or later."""
    late = ("Act V", "Act VI", "Act VII", "Act VIII", "Act IX", "Act X")
    caps = json.loads(sb.read("data/capabilities.json"))
    for tool, spec in sorted(caps.items()):
        acts = [c.get("act", "") for c in spec.get("course", [])]
        if acts and all(a.startswith(late) and not a.startswith("Act IV") for a in acts) \
                and " " not in tool:
            return tool
    raise AssertionError("no late-introduced tool on the roster")


MUTATIONS = {
    "shape.act-files": lambda sb: sb.remove(os.path.dirname(first_lesson(sb)) + "/diagnose.md"),
    "budget.declared-path-exists": lambda sb: sb.remove("illustrations/MANIFEST.md"),
    "budget.harness-module-lines": lambda sb: sb.write(
        "tools/harness/model.py", sb.read("tools/harness/model.py") + "#\n" * 400),
    "budget.lesson-words": lambda sb: sb.write(
        first_lesson(sb), sb.read(first_lesson(sb)) + "word " * 11_000),
    "exceptions.unused": lambda sb: sub_once(
        sb, "tools/harness/exceptions.py", r"^PREDICTION_EXEMPT: dict\[str, str\] = \{",
        "PREDICTION_EXEMPT: dict[str, str] = {'" +
        first_lesson(sb).split("/", 1)[1] + "': 'test',"),
    "lesson.baseline-stale": lambda sb: sb.write(
        "tools/harness/baseline.tsv", sb.read("tools/harness/baseline.tsv") +
        "course/act-01-x/99-gone.md\tlesson.new-words\t1\n"),
    "curriculum.schema": lambda sb: edit_json(sb, "data/curriculum.json", lambda d:
        d["concepts"].update({"bogus": {"name": "bogus", "introduced": "act-01-x/99-no.md"}})),
    "curriculum.acyclic": lambda sb: edit_json(sb, "data/curriculum.json", lambda d: (
        d["concepts"]["pod"].setdefault("needs", []).append("ephemeral-container"))),
    "curriculum.order": lambda sb: edit_json(sb, "data/curriculum.json", lambda d: (
        d["concepts"]["dns"].setdefault("needs", []).append("pod"))),
    "curriculum.planned-built": lambda sb: sb.write(
        "course/" + sorted(json.loads(sb.read("data/curriculum.json"))
                                            ["planned"])[0], "# now built\n"),
    "curriculum.page-in-sync": lambda sb: sb.write(
        "docs/curriculum.md", sb.read("docs/curriculum.md") + "\nstale\n"),
    "river.no-uphill-tool": lambda sb: sb.write(
        first_lesson(sb), sb.read(first_lesson(sb)) + f"\n```bash\n# [lab]\n{_late_tool(sb)} -h\n```\n"),
    "graph.course-citation-resolves": lambda sb: edit_json(
        sb, "data/capabilities.json", lambda d: d[_cap_entry(sb)].setdefault("course", [])
        .append({"act": "Act I", "lesson": "Lesson 99", "cmd": "x"})),
    "graph.lesson-reachable": _orphan,
    "index.freshness": _orphan,
    "map.vs-build": lambda sb: sb.write("docs/journey-map.md", re.sub(
        r"(?i)roadmap|not yet written|what's built", "x", sb.read("docs/journey-map.md"))),
    "counts.published": lambda sb: sub_once(
        sb, "docs/journey-map.md", r"all [\d,]+ words, nothing skipped", "all 1 words, nothing skipped"),
    "commands.table-coverage": lambda sb: sub_once(
        sb, "docs/notes/per-act-commands.md", r"^(\| `[^|]*\|)[^|]+\|", r"\1  |"),
    "commands.runnable-citations": lambda sb: sb.write(
        first_lesson(sb), sb.read(first_lesson(sb)) + "\nSee `man 8 ip`.\n"),
    "reference.pages-fresh": lambda sb: sb.write(
        "reference/tools/ss.md", sb.read("reference/tools/ss.md") + "\nhand edit\n"),
    "reference.commands-verified": lambda sb: edit_json(
        sb, "data/reference.json", lambda d: d["tools"]["ss"]["examples"].append(
            ["ss --not-a-real-flag", "never run in the lab"])),
    "reference.no-course-links": lambda sb: sb.write(
        "reference/index.md", sb.read("reference/index.md") + "\n[a lesson](../course/README.md)\n"),
    "reference.page-budget": lambda sb: sb.write(
        "reference/tools/ss.md", sb.read("reference/tools/ss.md") + ("word " * 500) + "\n"),
    "capabilities.standing": lambda sb: edit_json(
        sb, "data/capabilities.json", lambda d: d[_cap_entry(sb)]["standing"].update(
            {"level": "bogus"})),
    "capabilities.keys": lambda sb: edit_json(
        sb, "data/capabilities.json", lambda d: d[_cap_entry(sb)].update(
            {"keys": [[f"-{c}", "x"] for c in "abcde"]})),
    "illustrations.placement": lambda sb: sb.write(
        "illustrations/MANIFEST.md", sb.read("illustrations/MANIFEST.md") +
        "\n- `99-fake/fake.svg`\n"),
    "routes.step-globs-resolve": lambda sb: sub_once(
        sb, "data/routes.json", r'"include": \["([^"]+)"', '"include": ["no-such-dir/**"'),
    "routes.reorder-covers-course": lambda sb: edit_json(
        sb, "data/routes.json", lambda d: d.update(
            {"Z": {"name": "test", "page": "docs/the-platform-path.md", "kind": "reorder",
                   "steps": [{"n": 1, "include": ["00-orientation/**"]}]}})),
    "routes.published-figures": lambda sb: sub_once(
        sb, "docs/the-platform-path.md", r"(\| \*\*1\*\* \|[^|]*\| )[\d,]+( \|)", r"\g<1>1\g<2>"),
}
COVERS |= set(MUTATIONS)


class RepoRules(unittest.TestCase):
    pass


def _make(invariant: str, mutate):
    def test(self):
        sb = Sandbox()
        try:
            before = sb.count(invariant)
            mutate(sb)
            after = sb.count(invariant)
            self.assertGreater(after, before,
                               f"{invariant} did not report the break ({before} → {after})")
        finally:
            sb.close()
    return test


for _inv, _mut in MUTATIONS.items():
    setattr(RepoRules, "test_" + re.sub(r"\W", "_", _inv), _make(_inv, _mut))


if __name__ == "__main__":
    unittest.main()
