"""AI mode without network: the model call is mocked so grounding and citation logic can be tested."""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
for _var in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "CAMPUSCOMPASS_LLM_PROVIDER"):
    os.environ.pop(_var, None)
from campuscompass import engine, llm  # noqa: E402

HISTORY = [{"role": "user", "content": "email me at jane.doe@gmail.com"}, {"role": "assistant", "content": "ok"}]


class AiPathTests(unittest.TestCase):
    def run_with(self, model_text, question="How do I set up a payment plan?"):
        seen = {}

        def fake_compose(message, history, passages, style, today=None, general=False):
            seen["passages"] = passages
            return model_text
        with mock.patch.object(llm, "ai_enabled", return_value=True), mock.patch.object(llm, "compose", side_effect=fake_compose):
            return engine.answer(question, HISTORY), seen

    def test_grounded_answer_is_used_with_cited_sources(self):
        result, seen = self.run_with("Enroll in the Illumia plan from My Account → Payment Plans [1]. A first payment is required [1].")
        self.assertEqual(result["mode"], "ai-rag")
        self.assertEqual(result["topicId"], "payment_plan")
        self.assertEqual(seen["passages"][0].id, "payment_plan")
        self.assertTrue(any("tuition-payment-plan" in s["url"] for s in result["sources"]))
        self.assertTrue(any(p.kind == "manual" for p in seen["passages"]), "handbook sections should be given to the model")

    def test_citation_numbers_match_the_visible_source_list(self):
        _, seen = self.run_with("Open My Account [1].")
        passages = seen["passages"]
        other = next(i for i, p in enumerate(passages, 1) if p.sources and p.sources[0]["url"] != passages[0].sources[0]["url"])
        result, _ = self.run_with(f"First step [{other}]. Second step [1, {other}]. Third step [99]. Fourth step [{other}] [{other}].")
        self.assertEqual(result["answer"], "First step [1]. Second step [2][1]. Third step. Fourth step [1].")
        self.assertEqual(result["sources"][0]["url"], passages[other - 1].sources[0]["url"])
        self.assertEqual(result["sources"][1]["url"], passages[0].sources[0]["url"])

    def test_invented_specifics_fall_back_to_curated_answer(self):
        result, _ = self.run_with("The plan costs $45 and is due March 3. Call 516-555-0199.")
        self.assertEqual(result["mode"], "knowledge-only")
        self.assertIn("couldn't verify", result["notice"])
        self.assertIn("Payment Plans", result["answer"])

    def test_model_failure_falls_back(self):
        result, _ = self.run_with(None)
        self.assertEqual(result["mode"], "knowledge-only")
        self.assertIn("unavailable", result["notice"])

    def test_uncovered_question_still_gets_ai_answer_with_office_sources(self):
        result, seen = self.run_with("I don't have verified NYIT information on that; the Student Service HUB Offices page can direct you [1].",
                                     question="Does NYIT have a mascot costume rental?")
        self.assertEqual(result["mode"], "ai-rag")
        self.assertEqual(result["intent"], "general")
        self.assertTrue(seen["passages"])

    def test_crisis_never_reaches_model(self):
        with mock.patch.object(llm, "ai_enabled", return_value=True), mock.patch.object(llm, "compose") as compose:
            engine.answer("I want to end my life")
            compose.assert_not_called()


class GroundingCheckTests(unittest.TestCase):
    def test_detects_unsupported_details(self):
        evidence = "Applications are due October 2, 2026. Email graduation@nyit.edu."
        self.assertEqual(llm.ungrounded_specifics("Apply by October 2 via graduation@nyit.edu.", evidence), [])
        self.assertEqual(llm.ungrounded_specifics("Call 988 or 911 if you are in crisis.", evidence), [])
        missing = llm.ungrounded_specifics("The fee is $150, due Nov 30, see https://example.com", evidence)
        self.assertEqual(len(missing), 3)

    def test_citation_parsing(self):
        self.assertEqual(llm.cited_numbers("Do this [2]. Then that [1][2]."), [1, 2])

    def test_default_model_is_current(self):
        with mock.patch.dict(os.environ, {"OPENAI_MODEL": ""}):
            self.assertEqual(llm.model_name(), "gpt-6-luna")


if __name__ == "__main__":
    unittest.main()
