"""Routing accuracy on labelled question sets (no API calls)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
import run_eval  # noqa: E402


class EvalTests(unittest.TestCase):
    def test_gold_set(self):
        report = run_eval.evaluate(run_eval.load(ROOT / "eval" / "gold_questions.csv"))
        self.assertGreaterEqual(report["accuracy"], 0.95, report["errors"])

    def test_holdout_set(self):
        report = run_eval.evaluate(run_eval.load(ROOT / "eval" / "holdout_questions.csv"))
        self.assertGreaterEqual(report["accuracy"], 0.9, report["errors"])

    def test_official_page_questions(self):
        """Casual student wording for the guides written from official NYIT pages."""
        report = run_eval.evaluate(run_eval.load(ROOT / "eval" / "official_questions.csv"))
        self.assertGreaterEqual(report["accuracy"], 0.97, report["errors"])
        self.assertLessEqual(report["fallback_rate"], 0.01)


if __name__ == "__main__":
    unittest.main()
