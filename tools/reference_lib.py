"""The reference section: curated data in, pages out.

`data/reference.json` is the hand-written half: which tools earn a page, what to reach for each
one for, the commands worth knowing, and the cheat sheets. `data/capabilities.json` is the
lab-verified half: every command printed on a reference page must appear there, so a page can never
promise a command nobody ran. This module renders and checks; `gen_reference.py` writes the files
and `harness/invariants/reference_pages.py` fails the build when they drift.

Shape of a tool page, kept short on purpose (a reader opens it mid-incident):

    title, one line  ->  mode  ->  reach for it when  ->  examples  ->  flags  ->  watch out  ->  see also
"""
from __future__ import annotations
import json, os, re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(REPO, "data", "reference.json")
CAPS = os.path.join(REPO, "data", "capabilities.json")
OUT = os.path.join(REPO, "reference")

MAX_EXAMPLES = 8
MAX_FLAGS = 6
PAGE_WORD_BUDGET = 450

MODE_LABEL = {"read-only": "read-only", "mutate": "changes state", "live": "live"}


def load() -> tuple[dict, dict]:
    with open(DATA, encoding="utf-8") as f:
        data = json.load(f)
    with open(CAPS, encoding="utf-8") as f:
        caps = json.load(f)
    return data, caps


def known_commands(caps: dict) -> set[str]:
    return {cmd for entry in caps.values() for _g, cmds in entry["caps"] for cmd, _w in cmds}


def validate(data: dict, caps: dict) -> list[str]:
    problems: list[str] = []
    known = known_commands(caps)
    tools, sheets = data["tools"], data["sheets"]
    sheet_ids = {s["id"] for s in sheets}
    for tid, t in tools.items():
        if tid not in caps:
            problems.append(f"tool {tid}: not in data/capabilities.json")
        if t["group"] not in data["groups"]:
            problems.append(f"tool {tid}: unknown group {t['group']!r}")
        if not t["use_when"]:
            problems.append(f"tool {tid}: no 'reach for it when'")
        if len(t["examples"]) > MAX_EXAMPLES:
            problems.append(f"tool {tid}: {len(t['examples'])} examples (max {MAX_EXAMPLES})")
        if len(t["flags"]) > MAX_FLAGS:
            problems.append(f"tool {tid}: {len(t['flags'])} flags (max {MAX_FLAGS})")
        for cmd, _c in t["examples"]:
            if cmd not in known:
                problems.append(f"tool {tid}: command not in capabilities.json: {cmd}")
        for s in t["see_also"]:
            if s.startswith("sheet:"):
                if s[6:] not in sheet_ids:
                    problems.append(f"tool {tid}: unknown sheet {s}")
            elif s not in tools:
                problems.append(f"tool {tid}: see-also {s!r} is not a reference tool")
    for sh in sheets:
        for sec in sh["sections"]:
            for cmd, _c in sec["items"]:
                if cmd not in known:
                    problems.append(f"sheet {sh['id']}: command not in capabilities.json: {cmd}")
    return problems


def _aligned(items: list[list[str]]) -> str:
    """One command per line with its comment in a shared column, as in the kubectl quick reference."""
    width = max(len(c) for c, _ in items)
    width = min(width, 58)
    lines = []
    for cmd, note in items:
        pad = " " * max(2, width - len(cmd) + 2)
        lines.append(f"{cmd}{pad}# {note}")
    return "\n".join(lines)


def _mode(caps_entry: dict) -> str:
    return " · ".join(MODE_LABEL.get(m, m) for m in caps_entry["mode"])


def render_tool(tid: str, t: dict, caps: dict, data: dict) -> str:
    sheets = {s["id"]: s for s in data["sheets"]}
    L = [f"# {tid}", "", t["one"], "", f"**Mode:** {_mode(caps[tid])}", "",
         "## Reach for it when", ""]
    L += [f"- {w}" for w in t["use_when"]]
    L += ["", "## Examples", "", "```bash", _aligned(t["examples"]), "```", "",
          "## Flags that matter", "", "| Flag | Means |", "|---|---|"]
    L += [f"| `{f}` | {m} |" for f, m in t["flags"]]
    L += ["", "## Watch out", ""] + [f"- {w}" for w in t["watch_out"]]
    if t.get("kube"):
        L += ["", "## In containers and Kubernetes", "", t["kube"]]
    links = []
    for s in t["see_also"]:
        if s.startswith("sheet:"):
            links.append(f"[{sheets[s[6:]]['title']} cheat sheet](../cheatsheets/{s[6:]}.md)")
        else:
            links.append(f"[`{s}`]({s}.md)")
    if links:
        L += ["", "## See also", "", " · ".join(links)]
    return "\n".join(L) + "\n"


def render_index(data: dict, caps: dict) -> str:
    L = ["# Tools A–Z", "",
         "The tools worth knowing by heart. Each page is one screen: when to reach for it, the commands "
         "that matter, and what trips people up.", ""]
    by_group: dict[str, list[str]] = {g: [] for g in data["groups"]}
    for tid, t in data["tools"].items():
        by_group[t["group"]].append(tid)
    for g in data["groups"]:
        ids = sorted(by_group[g])
        if not ids:
            continue
        L += [f"## {g}", "", "| Tool | What it does | Mode |", "|---|---|---|"]
        for tid in ids:
            L.append(f"| [`{tid}`]({tid}.md) | {data['tools'][tid]['one']} | {_mode(caps[tid])} |")
        L.append("")
    L += ["## All tools, alphabetically", "",
          " · ".join(f"[`{tid}`]({tid}.md)" for tid in sorted(data["tools"]))]
    return "\n".join(L) + "\n"


def render_sheet(sh: dict) -> str:
    L = [f"# {sh['title']}", "", sh["intro"], ""]
    for sec in sh["sections"]:
        L += [f"## {sec['title']}", "", "```bash", _aligned(sec["items"]), "```", ""]
    return "\n".join(L).rstrip("\n") + "\n"


def render_sheet_index(data: dict) -> str:
    L = ["# Cheat sheets", "",
         "One screen each, grouped by what you are trying to do. Every command here has been run in the lab.", "",
         "| Sheet | For |", "|---|---|"]
    for s in data["sheets"]:
        L.append(f"| [{s['title']}]({s['id']}.md) | {s['intro']} |")
    return "\n".join(L) + "\n"


def render_all(data: dict, caps: dict) -> dict[str, str]:
    """Relative path (under reference/) -> file text, for every generated page."""
    out = {"tools/index.md": render_index(data, caps), "cheatsheets/index.md": render_sheet_index(data)}
    for tid, t in data["tools"].items():
        out[f"tools/{tid}.md"] = render_tool(tid, t, caps, data)
    for sh in data["sheets"]:
        out[f"cheatsheets/{sh['id']}.md"] = render_sheet(sh)
    return out


def prose_words(text: str) -> int:
    body = re.sub(r"```.*?```", " ", text, flags=re.S)
    return len(re.findall(r"\w+", body))
