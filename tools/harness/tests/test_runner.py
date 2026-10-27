"""The runner's contracts: it fails closed, it rejects untyped results, and its CLI is honest
about usage and severity."""
from __future__ import annotations
import json, os, subprocess, sys, unittest

from support import TOOLS, Course, run

sys.path.insert(0, TOOLS)

from harness.model import FAIL, WARN, Finding  # noqa: E402
from harness.registry import Registry  # noqa: E402

COVERS = {"harness.crash", "harness.contract"}


class Runner(unittest.TestCase):
    def test_a_crashing_check_fails_instead_of_passing(self):
        reg = Registry()
        reg.register("demo.crash", lambda files: 1 / 0, rationale="a check that raises an exception")
        found = reg.run(reg.all(), [])
        self.assertEqual([(f.invariant, f.severity) for f in found], [("harness.crash", FAIL)])
        self.assertIn("ZeroDivisionError", found[0].message)

    def test_an_untyped_result_is_a_contract_failure(self):
        reg = Registry()
        reg.register("demo.tuple", lambda files: [("WARN", "old shape")],
                     rationale="a check returning the old tuple shape")
        found = reg.run(reg.all(), [])
        self.assertEqual([f.invariant for f in found], ["harness.contract"])

    def test_results_are_sorted_failures_first(self):
        reg = Registry()
        reg.register("demo.mixed", lambda files: [Finding("demo.mixed", WARN, "w", "b"),
                                                  Finding("demo.mixed", FAIL, "f", "a")],
                     rationale="a check returning both severities")
        self.assertEqual([f.severity for f in reg.run(reg.all(), [])], [FAIL, WARN])

    def test_every_invariant_needs_a_rationale(self):
        with self.assertRaises(ValueError):
            Registry().register("demo.why", lambda files: [], rationale="")

    def test_unknown_only_id_is_a_usage_error(self):
        r = subprocess.run([sys.executable, "-m", "harness", "--only", "no.such-rule"],
                           cwd=TOOLS, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)

    def test_strict_fails_on_warnings(self):
        course = Course()
        try:
            course.write("tools/harness/baseline.tsv",
                         "course/act-01-demo/01-first.md\t"
                         "lesson.command-location\t3\n")
            lesson = course.path("01-first.md")
            self.assertEqual(run(course.root, lesson)[0], 0)
            self.assertEqual(run(course.root, "--strict", lesson)[0], 1)
        finally:
            course.close()

    def test_sarif_is_well_formed(self):
        r = subprocess.run([sys.executable, "-m", "harness", "--format", "sarif",
                            "--only", "links.resolve"], cwd=TOOLS, capture_output=True, text=True)
        doc = json.loads(r.stdout)
        self.assertEqual(doc["version"], "2.1.0")
        rules = doc["runs"][0]["tool"]["driver"]["rules"]
        self.assertTrue(all(rule["fullDescription"]["text"] for rule in rules))


if __name__ == "__main__":
    unittest.main()
