"""Every registered invariant has a test that proves it can fire.

A rule nobody has seen fail is a rule that may already check nothing. Each test module declares
the ids it covers in `COVERS`; this test fails when a registered id is in none of them, or when a
module claims an id the registry does not have.
"""
from __future__ import annotations
import sys, unittest

import test_file_rules, test_repo_rules, test_runner
from support import TOOLS

sys.path.insert(0, TOOLS)

from harness.registry import REGISTRY  # noqa: E402
from harness import invariants  # noqa: E402,F401

RUNNER_IDS = {"harness.crash", "harness.contract"}


class Contract(unittest.TestCase):
    def test_every_invariant_is_tested(self):
        covered = test_file_rules.COVERS | test_repo_rules.COVERS | test_runner.COVERS
        missing = sorted(REGISTRY.ids() - covered)
        self.assertEqual(missing, [], f"invariants with no test: {missing}")

    def test_no_test_claims_an_unknown_invariant(self):
        covered = test_file_rules.COVERS | test_repo_rules.COVERS | test_runner.COVERS
        unknown = sorted(covered - REGISTRY.ids() - RUNNER_IDS)
        self.assertEqual(unknown, [], f"tests claim invariants that do not exist: {unknown}")


if __name__ == "__main__":
    unittest.main()
