import unittest

from evaluation.cases import build
from evaluation.run import score, wilson
from reviewbot.core import Finding, added_lines


class EvaluationTests(unittest.TestCase):
    def test_cases_have_valid_labels_and_do_not_change_size(self):
        cases = build()
        self.assertEqual(sum(bool(case["lines"]) for case in cases), 50)
        self.assertEqual(len(cases), 70)
        for case in cases:
            lines = {(path, line) for path, line, _ in added_lines(case["diff"])}
            self.assertTrue(all((case["path"], line) in lines for line in case["lines"]), case["id"])

    def test_right_line_with_wrong_diagnosis_is_a_false_positive(self):
        cases = [
            {"id": "a", "category": "x", "lines": [2]},
            {"id": "b", "category": "x", "lines": [2]},
            {"id": "c", "category": "x", "lines": []},
        ]
        findings = {"a": [Finding("high", 3, "right", "")], "b": [Finding("high", 2, "wrong", "")], "c": []}
        verdicts = {
            "a:deterministic:3:right": {"describes_defect": True},
            "b:deterministic:2:wrong": {"describes_defect": False},
        }
        result = score(cases, findings, verdicts, 0.5)
        self.assertEqual((result["defects_found"], result["found_on_labeled_line"]), (1, 0))
        self.assertEqual((result["precision"], result["recall"]), (0.5, 0.5))
        self.assertEqual((result["clean_flagged"], result["missed"]), (0, ["b"]))
        self.assertEqual(result["cost_per_defect_found_usd"], 0.5)

    def test_wilson_interval_stays_inside_bounds(self):
        self.assertEqual(wilson(0, 0), None)
        self.assertEqual(wilson(5, 5)[1], 1)
        self.assertEqual(wilson(5, 10), [0.237, 0.763])
