"""The registration table: the one page to read to know what this harness enforces.

Each row is (id, check, severity, scope, rationale). Every id must have a test in
`tools/harness/tests/` — `test_contract.py` fails otherwise.
"""
from __future__ import annotations

from ..model import FAIL, FILE, REPO_WIDE, WARN
from ..registry import REGISTRY
from . import (budgets, capabilities, commands, counts, curriculum, freshness, illustrations,
               lesson, links, reference_pages, river, shape, stale)
from . import routes as routes_inv

_TABLE = [
    # ── Hard gates ──────────────────────────────────────────────────────────────────────────
    ("links.resolve", links.check_links, FAIL, FILE,
     "A relative link that does not resolve is a 404 for a reader and a lie in a reference table."),
    ("shape.act-files", shape.check_act_shape, FAIL, REPO_WIDE,
     "An act missing test-yourself/diagnose promises drills the site does not have."),
    ("shape.predict-first", shape.check_prediction, FAIL, FILE,
     "A lesson with no prediction hands over an answer to a question the reader does not hold."),
    ("shape.ladder", shape.check_ladder, FAIL, FILE,
     "Every lesson closes its rung: a milestone to self-assess against, and the next question."),
    ("shape.milestone-length", shape.check_milestone_length, FAIL, FILE,
     "A milestone over 100 words has become a recap; nobody self-assesses against a list."),
    ("lesson.command-location", lesson.CHECKS["lesson.command-location"], FAIL, FILE,
     "Every shell block says where it runs — Mac, node or Pod. Readers asked 'where do I run "
     "this?' more than any other question."),
    ("lesson.new-words", lesson.CHECKS["lesson.new-words"], FAIL, FILE,
     "Each lesson names its new words, at most five, so the reader always knows what is new."),
    ("lesson.check-yourself", lesson.CHECKS["lesson.check-yourself"], FAIL, FILE,
     "A lesson ends with a question the reader answers before reading the answer."),
    ("lesson.where-you-are-now", lesson.CHECKS["lesson.where-you-are-now"], FAIL, FILE,
     "A lesson ends by saying what the reader can now do and which question it raises next."),
    ("lesson.table-columns", lesson.CHECKS["lesson.table-columns"], FAIL, FILE,
     "Tables wider than four columns break on the site and on a phone."),
    ("lesson.prose-length", lesson.CHECKS["lesson.prose-length"], FAIL, FILE,
     "One idea per lesson, about 1,500–2,000 words of prose; split rather than grow."),
    ("terms.undefined-acronym", lesson.CHECKS["terms.undefined-acronym"], FAIL, FILE,
     "An acronym nobody spelled out is a wall for a reader who does not carry earlier lessons."),
    ("curriculum.schema", curriculum.check_schema, FAIL, REPO_WIDE,
     "Every id in the curriculum graph resolves, and planned lessons open on a use case."),
    ("curriculum.acyclic", curriculum.check_acyclic, FAIL, REPO_WIDE,
     "A prerequisite cycle means two concepts each require the other: no reading order exists."),
    ("curriculum.order", curriculum.check_order, FAIL, REPO_WIDE,
     "Nothing may be needed before it is introduced — by a concept, a planned lesson or a "
     "capstone phase."),
    ("curriculum.new-words", curriculum.check_new_words, FAIL, FILE,
     "A lesson's New words introduce only what is introduced there; a second introduction is a "
     "duplicate unless declared."),
    ("reference.pages-fresh", reference_pages.check_pages_fresh, FAIL, REPO_WIDE,
     "A hand-edited generated page is silently overwritten by the next run."),
    ("reference.commands-verified", reference_pages.check_commands_verified, FAIL, REPO_WIDE,
     "A reference that prints a command nobody ran in the lab is a guess with a code block."),
    ("reference.no-course-links", reference_pages.check_no_course_links, FAIL, REPO_WIDE,
     "After the course the lessons are not the reader's context; a reference page must stand alone."),
    ("budget.harness-module-lines", budgets.check_module_budget, FAIL, REPO_WIDE,
     "No harness module past 350 lines: a file you cannot hold in your head hides duplication."),
    ("budget.declared-path-exists", budgets.check_declared_paths, FAIL, REPO_WIDE,
     "A checker whose target has moved passes silently, which is the worst available outcome."),

    # ── Signals a human should judge (CI runs --strict, so these block too) ─────────────────
    ("exceptions.unused", stale.check_unused_exceptions, WARN, REPO_WIDE,
     "An exception that excuses nothing is a stale claim; the list may only shrink to what is true."),
    ("lesson.baseline-stale", lesson.check_baseline_entries, WARN, REPO_WIDE,
     "A ratchet entry for a file that no longer exists is a stale exception."),
    ("curriculum.planned-built", curriculum.check_planned_built, WARN, REPO_WIDE,
     "A planned lesson that now exists must leave the plan, or the plan lies about what is left."),
    ("curriculum.page-in-sync", curriculum.check_page_in_sync, WARN, REPO_WIDE,
     "The generated curriculum page must match its JSON, or the reader sees an old plan."),
    ("river.no-uphill-tool", river.check_river, WARN, REPO_WIDE,
     "Nothing may hand the reader a tool they have not been given. Fenced blocks only."),
    ("graph.course-citation-resolves", river.check_course_citations, WARN, REPO_WIDE,
     "Link integrity cannot reach inside JSON; a citation to a renamed lesson is a lie in a table."),
    ("graph.lesson-reachable", river.check_lesson_reachable, WARN, REPO_WIDE,
     "A lesson linked from nothing is a lesson no reader arrives at."),
    ("index.freshness", freshness.check_index_freshness, WARN, REPO_WIDE,
     "A lesson absent from lesson-index cannot be found without reading the whole course."),
    ("map.vs-build", freshness.check_map_vs_build, WARN, REPO_WIDE,
     "Unbuilt stages must read as unbuilt, or the map promises road that is not paved."),
    ("counts.published", counts.check_wordcounts, WARN, REPO_WIDE,
     "Published figures about the course's size must match measurement."),
    ("commands.table-coverage", commands.check_command_table_coverage, WARN, REPO_WIDE,
     "A tool missing from SHELL_COMMANDS is documented as runnable and rendered as plaintext."),
    ("commands.runnable-citations", commands.check_runnable_citations, WARN, REPO_WIDE,
     "A cited man page that does not exist in the lab is a dead end mid-lesson."),
    ("reference.page-budget", reference_pages.check_page_budget, WARN, REPO_WIDE,
     "A reference page is read mid-incident; past about 450 words of prose it is an essay."),
    ("capabilities.standing", capabilities.check_standing, WARN, REPO_WIDE,
     "A tool recommended as current must still be current, and the repo must show its work."),
    ("capabilities.keys", capabilities.check_keys, WARN, REPO_WIDE,
     "At most four keys per tool, and each must appear in a command the course actually runs."),
    ("illustrations.placement", illustrations.check_illustration_placement, WARN, REPO_WIDE,
     "An illustration referenced by nothing is either unplaced or unfindable."),
    ("budget.lesson-words", budgets.check_lesson_budget, WARN, REPO_WIDE,
     "A lesson far past the course's distribution is two lessons wearing one filename."),
    ("routes.step-globs-resolve", routes_inv.check_step_globs_resolve, WARN, REPO_WIDE,
     "A renamed lesson can silently shrink a route step."),
    ("routes.reorder-covers-course", routes_inv.check_reorder_covers_course, WARN, REPO_WIDE,
     "A `kind: reorder` route's steps must partition the whole course, once each."),
    ("routes.published-figures", routes_inv.check_published_figures, WARN, REPO_WIDE,
     "A route page's printed Words/Drills must match what its own globs compute today."),
]

for _id, _fn, _sev, _scope, _why in _TABLE:
    REGISTRY.register(_id, _fn, severity=_sev, scope=_scope, rationale=_why)
