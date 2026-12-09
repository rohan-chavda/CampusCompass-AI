"""General-knowledge tier: curated facts, utilities, off-topic safety and the AI general fallback (mocked)."""
import csv
import datetime as dt
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for _var in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "CAMPUSCOMPASS_LLM_PROVIDER"):
    os.environ.pop(_var, None)
from campuscompass import engine, general, llm  # noqa: E402
from campuscompass.corpus import BY_ID  # noqa: E402


def ask(q, **kw):
    return engine.answer(q, [], **kw)


class GeneralKnowledgeTests(unittest.TestCase):
    def test_general_question_set(self):
        with (ROOT / "eval" / "general_questions.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        misses = [(r["question"], ask(r["question"])["topicId"]) for r in rows if ask(r["question"])["topicId"] != r["expected"]]
        self.assertLessEqual(len(misses), 1, misses)

    def test_general_answers_are_labelled_and_not_nyit(self):
        r = ask("What is the capital of France?")
        self.assertEqual(r["mode"], "general")
        self.assertEqual(r["intent"], "general")
        self.assertIn("Paris", r["answer"])
        self.assertIn("General knowledge", r["answer"])

    def test_dataset_is_well_formed(self):
        self.assertGreaterEqual(len(general.FACTS), 150)
        self.assertEqual(len({f.id for f in general.FACTS}), len(general.FACTS))
        for f in general.FACTS:
            self.assertTrue(f.answer and f.questions, f.id)
            if f.source:
                self.assertTrue(f.source["url"].startswith("https://"), f.id)

    def test_off_topic_never_returns_an_unrelated_nyit_article(self):
        # The original bug: "i lost my id card" answered with tuition payment methods.
        for q in ["what is the meaning of life", "how tall is the eiffel tower", "who won the super bowl",
                  "give me a pancake recipe", "what is the capital of wakanda", "how do I pay for the subway"]:
            r = ask(q)
            self.assertNotIn(r["topicId"], BY_ID, (q, r["topicId"]))

    def test_nyit_questions_still_use_verified_guides(self):
        cases = {"i lost my id card": "onecard_id", "where can I eat on campus": "dining", "How do I pay my tuition?": "payments",
                 "what is opt": "opt", "I lost my wallet": "campus_security", "what's my gpa": "grades"}
        for q, expected in cases.items():
            self.assertEqual(ask(q)["topicId"], expected, q)

    def test_unknown_general_question_without_ai_is_honest(self):
        r = ask("how tall is the eiffel tower")
        self.assertEqual(r["intent"], "fallback")
        self.assertIn("won't guess", r["answer"])
        self.assertIn("AI mode", r["answer"])


class UtilityTests(unittest.TestCase):
    def test_math_and_units(self):
        self.assertIn("36", ask("what is 15% of 240")["answer"])
        self.assertIn("87", ask("12*7+3")["answer"])
        self.assertIn("6.2137", ask("convert 10 km to miles")["answer"])
        self.assertIn("212", ask("convert 100 c to f")["answer"])

    def test_date(self):
        r = engine.answer("what is today's date", [], today=dt.date(2026, 12, 9))
        self.assertIn("December 9, 2026", r["answer"])

    def test_no_code_execution(self):
        self.assertIsNone(general.utility_answer("__import__('os').system('ls')"))
        self.assertIsNone(general.utility_answer("9**9**9"))


class AiGeneralTests(unittest.TestCase):
    def run_with(self, text, question="how tall is the eiffel tower"):
        seen = {}

        def fake(message, history, passages, style, today=None, general=False):
            seen["general"] = general
            return text
        with mock.patch.object(llm, "ai_enabled", return_value=True), mock.patch.object(llm, "compose", side_effect=fake):
            return engine.answer(question, []), seen

    def test_ai_answers_general_questions(self):
        r, seen = self.run_with("The Eiffel Tower is about 330 meters tall, including its antennas.")
        self.assertTrue(seen["general"])
        self.assertEqual(r["mode"], "ai-general")
        self.assertIn("330", r["answer"])
        self.assertIn("not NYIT-verified", r["answer"])

    def test_ai_general_cannot_invent_nyit_facts(self):
        r, _ = self.run_with("NYIT's tower tour costs $25 and runs on March 3.")
        self.assertNotEqual(r["mode"], "ai-general")
        self.assertNotIn("$25", r["answer"])

    def test_nyit_question_uses_grounded_prompt(self):
        _, seen = self.run_with("Enroll from My Account [1].", question="How do I set up a payment plan?")
        self.assertFalse(seen["general"])


if __name__ == "__main__":
    unittest.main()
