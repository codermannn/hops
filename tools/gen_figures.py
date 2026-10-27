#!/usr/bin/env python3
"""gen_figures.py — measure the course and write `data/figures.json`, the one place figures live.

    python3 tools/gen_figures.py            # write data/figures.json
    python3 tools/gen_figures.py --check    # exit 1 if the file is stale (for CI and the harness)
    python3 tools/gen_figures.py --report   # print the headline figures; write nothing
    python3 tools/gen_figures.py --gaps [N] # lessons with no diagram or picture, ranked by flow cues
    python3 tools/gen_figures.py --lesson act-05-kubernetes/05b-service-shapes.md   # one lesson vs its act

Every page that quotes a size (words, diagrams, snippets, drills, percentages) takes the number from
this file. See `figures_lib.py` for what each count means.
"""
from __future__ import annotations
import json, os, sys

import figures_lib as fl
import routes_lib as rl

OUT = os.path.join(rl.REPO, "data", "figures.json")


def render(doc: dict) -> str:
    return json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=False) + "\n"


def main(argv: list[str]) -> int:
    doc = fl.measure()
    text = render(doc)
    c = doc["course"]

    if "--lesson" in argv:
        # One lesson against its act's median: the numbers to read before and after editing it.
        import statistics
        want = argv[argv.index("--lesson") + 1]
        key = next((k for k in doc["lessons"] if k == want or k.endswith("/" + want.lstrip("/"))
                    or want.endswith(k)), None)
        if key is None:
            print(f"no lesson matches {want!r} (paths are relative to course/)")
            return 2
        act = key.split("/", 1)[0]
        peers = [v for k, v in doc["lessons"].items() if k.startswith(act + "/")]
        print(f"{key}")
        for m in ("words", "diagrams", "pictures", "snippets", "outputs"):
            med = statistics.median(p[m] for p in peers)
            print(f"  {m:<9} {doc['lessons'][key][m]:>6,}   (median in {act}: {med:g})")
        return 0

    if "--gaps" in argv:
        # Lessons that describe a flow in prose and show no diagram or picture, most cue-dense first.
        n = int(argv[argv.index("--gaps") + 1]) if len(argv) > argv.index("--gaps") + 1 and argv[argv.index("--gaps") + 1].isdigit() else 25
        rows = [(k, v) for k, v in doc["lessons"].items()
                if v["diagrams"] == 0 and v["pictures"] == 0 and "/" in k and k.split("/")[1][:2].isdigit()]
        rows.sort(key=lambda kv: -kv[1]["flow_cues"] / max(kv[1]["words"], 1))
        print(f"{len(rows)} lessons have no diagram or picture; the {min(n, len(rows))} richest in flow cues:")
        for k, v in rows[:n]:
            print(f"  {v['flow_cues'] / max(v['words'], 1) * 1000:5.1f}/1k  {v['words']:>6,} words  {k}")
        return 0

    if "--report" in argv:
        print(f"course   {c['words']:>9,} words  {c['diagrams']:>4} diagrams  "
              f"{c['snippets']:>5} snippets  {c['outputs']:>5} outputs  {c['pictures']:>3} pictures  ({c['files']} files)")
        for a, v in doc["acts"].items():
            print(f"  {a:<30} {v['words']:>9,}  {v['diagrams']:>4}  {v['snippets']:>5}  {v['outputs']:>5}")
        return 0

    current = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
    if "--check" in argv:
        if current != text:
            print("data/figures.json is stale — run tools/gen_figures.py")
            return 1
        print(f"✓ data/figures.json is current ({c['words']:,} words, {c['diagrams']} diagrams, "
              f"{c['snippets']} snippets)")
        return 0

    if current == text:
        print("data/figures.json already up to date")
        return 0
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(text)
    print(f"wrote data/figures.json — {c['words']:,} words, {c['diagrams']} diagrams, "
          f"{c['snippets']} snippets, {c['outputs']} outputs")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
