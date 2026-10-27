"""Per-file rules, each against a synthetic course: the valid lesson passes, and one targeted break
fires exactly the rule it breaks."""
from __future__ import annotations
import json, unittest

from support import CURRICULUM, LESSON, Course

COVERS = {"links.resolve", "shape.predict-first", "shape.ladder", "shape.milestone-length",
          "lesson.command-location", "lesson.new-words", "lesson.check-yourself",
          "lesson.where-you-are-now", "lesson.table-columns", "lesson.prose-length",
          "curriculum.new-words", "terms.undefined-acronym"}


class FileRules(unittest.TestCase):
    def setUp(self) -> None:
        self.course = Course()

    def tearDown(self) -> None:
        self.course.close()

    def broken(self, old: str, new: str) -> list[str]:
        self.assertIn(old, LESSON, "the mutation must change the lesson")
        self.course.lesson(LESSON.replace(old, new))
        return self.course.check()[1]

    def test_valid_lesson_passes(self):
        code, found, _ = self.course.check()
        self.assertEqual(found, [])
        self.assertEqual(code, 0)

    def test_broken_link(self):
        self.assertIn("links.resolve", self.broken("(README.md)", "(missing.md)"))

    def test_no_prediction(self):
        self.assertIn("shape.predict-first", self.broken("Predict first", "Guess"))

    def test_no_milestone(self):
        text = LESSON.replace("You understand this when", "Then").replace("Where you are now", "So")
        self.course.lesson(text)
        self.assertIn("shape.ladder", self.course.check()[1])

    def test_no_forward_pointer(self):
        text = LESSON.replace("Next:", "See").replace("→", "")
        self.course.lesson(text)
        self.assertIn("shape.ladder", self.course.check()[1])

    def test_long_milestone(self):
        self.assertIn("shape.milestone-length",
                      self.broken("say why it printed that.", "say why. " + "word " * 120))

    def test_unlabelled_command(self):
        self.assertIn("lesson.command-location", self.broken("# [mac]\n", ""))

    def test_undefined_acronym(self):
        self.assertIn("terms.undefined-acronym",
                      self.broken("something the reader", "a VIP the reader"))

    def test_spelled_out_acronym_passes(self):
        self.assertNotIn("terms.undefined-acronym",
                         self.broken("something the reader",
                                     "a virtual IP (VIP) the reader"))

    def test_bold_acronym_counts_as_defined(self):
        self.assertNotIn("terms.undefined-acronym",
                         self.broken("something the reader", "a **VIP** the reader"))

    def test_lab_label_counts(self):
        self.assertNotIn("lesson.command-location", self.broken("# [mac]", "# [lab]"))

    def test_too_many_new_words(self):
        self.assertIn("lesson.new-words", self.broken("widget\n", "a · b · c · d · e · f\n"))

    def test_missing_new_words(self):
        self.assertIn("lesson.new-words", self.broken("**New words:** widget", ""))

    def test_no_check_yourself(self):
        self.assertIn("lesson.check-yourself", self.broken("Check yourself", "Also"))

    def test_no_where_you_are_now(self):
        self.assertIn("lesson.where-you-are-now", self.broken("Where you are now", "So"))

    def test_wide_table(self):
        table = "| a | b | c | d | e |\n|---|---|---|---|---|\n| 1 | 2 | 3 | 4 | 5 |\n\n"
        self.assertIn("lesson.table-columns", self.broken("The wall:", table + "The wall:"))

    def test_long_prose(self):
        self.assertIn("lesson.prose-length", self.broken("The wall:", "word " * 2100 + "The wall:"))

    def test_ratchet_allows_baseline_and_fails_above_it(self):
        self.course.lesson(LESSON.replace("# [mac]\n", ""))
        self.course.write("tools/harness/baseline.tsv",
                          "course/act-01-demo/01-first.md\t"
                          "lesson.command-location\t1\n")
        code, found, _ = self.course.check()
        self.assertNotIn("lesson.command-location", found)
        self.course.lesson(LESSON.replace("# [mac]\n", "") + "\n```bash\necho two\n```\n")
        code, found, _ = self.course.check()
        self.assertIn("lesson.command-location", found)
        self.assertEqual(code, 1)

    def test_ratchet_warns_when_baseline_is_loose(self):
        self.course.write("tools/harness/baseline.tsv",
                          "course/act-01-demo/01-first.md\t"
                          "lesson.command-location\t3\n")
        code, _found, report = self.course.check()
        sev = {f["severity"] for f in report["findings"] if f["invariant"] == "lesson.command-location"}
        self.assertEqual(sev, {"warn"})
        self.assertEqual(code, 0)

    def test_new_word_introduced_elsewhere(self):
        data = json.loads(json.dumps(CURRICULUM))
        data["concepts"]["widget"]["introduced"] = "act-01-demo/02-second.md"
        self.course.write("data/curriculum.json", json.dumps(data))
        self.assertIn("curriculum.new-words", self.course.check()[1])

    def test_new_word_reintroduction_can_be_declared(self):
        data = json.loads(json.dumps(CURRICULUM))
        data["concepts"]["widget"]["introduced"] = "act-01-demo/02-second.md"
        data["concepts"]["widget"]["reintroduced"] = {"act-01-demo/01-first.md": "a reminder"}
        self.course.write("data/curriculum.json", json.dumps(data))
        self.assertNotIn("curriculum.new-words", self.course.check()[1])


if __name__ == "__main__":
    unittest.main()
