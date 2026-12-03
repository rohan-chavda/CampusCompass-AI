"""Regression tests for campus conversation and retrieval logic."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.pop("OPENAI_API_KEY", None)
from main import DOCS, ChatRequest, chat, health, retrieve

class CampusCompassBridgeTests(unittest.TestCase):
    def test_corpus_and_intents(self):
        self.assertEqual(len(DOCS), 47)
        self.assertEqual(len({d["intent"] for d in DOCS}), 10)
        self.assertEqual(health()["documents"], 47)

    def test_hold_clarification(self):
        result = chat(ChatRequest(message="I have a hold"))
        self.assertIn("financial", result["answer"].lower())
        self.assertEqual(result["topicId"], "registration_holds")

    def test_financial_followup(self):
        previous = [{"role":"assistant","content":"Which type of hold?","topicId":"registration_holds"}]
        result = chat(ChatRequest(message="It says financial", history=previous))
        self.assertEqual(result["topicId"], "financial_hold")
        previous.append({"role":"assistant","content":result["answer"],"topicId":result["topicId"]})
        self.assertEqual(chat(ChatRequest(message="I already paid",history=previous))["topicId"],"payment_confirmation")

    def test_hold_still_there(self):
        history = [{"role":"assistant","content":"Check the award and hold","topicId":"scholarship_vs_balance"}]
        self.assertEqual(chat(ChatRequest(message="What if the hold is still there?",history=history))["topicId"],"financial_hold")

    def test_followup_what_should_i_do(self):
        history = [{"role":"assistant","content":"See your registration steps","topicId":"registration"}]
        text = chat(ChatRequest(message="What should I do?", history=history))["answer"].lower()
        self.assertIn("registration", text)

    def test_ambiguous_without_context(self):
        self.assertIn("what", chat(ChatRequest(message="what should i do"))["answer"].lower())

    def test_feedback(self):
        history = [{"role":"assistant","content":"Review payment posting","topicId":"financial_hold"}]
        text = chat(ChatRequest(message="you are confusing",history=history))["answer"].lower()
        self.assertIn("more simply", text)
        self.assertNotIn("couldn't match", text)

    def test_registration(self):
        result = chat(ChatRequest(message="How do I register for classes?"))
        self.assertEqual(result["topicId"], "registration")
        self.assertIn("Schedule Planner", result["answer"])

    def test_compound(self):
        result = chat(ChatRequest(message="My scholarship is missing and I have a registration hold. What do I do?"))
        self.assertEqual(result["topicId"], "scholarship_vs_balance")
        self.assertGreaterEqual(len(result["sources"]), 2)

    def test_study_skills(self):
        self.assertEqual(chat(ChatRequest(message="Explain active recall and spaced repetition"))["topicId"],"study_methods")

    def test_resume(self):
        self.assertEqual(chat(ChatRequest(message="How should I improve my internship resume?"))["topicId"],"resume")

    def test_checklist(self):
        self.assertIn("Checklist",chat(ChatRequest(message="How do I register for classes?",style="checklist"))["answer"])

    def test_privacy(self):
        self.assertEqual(chat(ChatRequest(message="My SSN is 123-45-6789"))["intent"],"out-of-scope")

    def test_immigration_scope(self):
        self.assertEqual(chat(ChatRequest(message="Am I eligible for OPT personally?"))["intent"],"out-of-scope")

    def test_unrelated(self):
        self.assertIsNone(retrieve("xylophone quasars"))

if __name__ == "__main__":
    unittest.main()
