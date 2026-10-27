"""Every declared exception to an invariant, in one place, each with its reason.

An exception is a claim that a rule does not apply here, and claims go stale: the lesson gets a
prediction, the seed gets taught earlier, the file is renamed. `exceptions.unused` reports any
exception below that no longer matches anything, so this file can only shrink to what is true.
"""
from __future__ import annotations

# shape.predict-first — lessons that are setup or framing rather than a question.
PREDICTION_EXEMPT: dict[str, str] = {}

# shape.act-files — acts allowed to ship without a diagnose.md.
DIAGNOSE_EXEMPT: dict[str, str] = {}

# river.no-uphill-tool — utilities the course assumes rather than teaches.
RIVER_BASELINE: dict[str, str] = {
    "cat": "POSIX coreutil; the course assumes file reading from the first page",
    "pgrep": "POSIX process lookup; assumed alongside `ps`, which orientation introduces",
    "readlink": "POSIX coreutil; the /proc symlink reading it supports is the lesson, not the tool",
}

# river.no-uphill-tool — genuine forward references: (tool, lesson-path-substring) -> why.
RIVER_SEEDS: dict[tuple[str, str], str] = {
    ("nc", "00-orientation/02-how-processes-communicate.md"):
        "`nc -l` opens a listening socket as a first look at 'a socket is a file'; Act I 05b "
        "teaches the TCP states underneath it. Shallow use before deep use, not uphill flow.",
    ("prometheus", "act-05-kubernetes/05-coredns.md"):
        "the Corefile's `prometheus` line is a CoreDNS plugin keyword, not the Prometheus tool",
}
