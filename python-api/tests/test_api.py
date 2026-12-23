"""API and conversation regression tests (ported from the original bridge and Next.js suites)."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
for _var in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "CAMPUSCOMPASS_LLM_PROVIDER"):
    os.environ.pop(_var, None)
from main import ChatRequest, chat, health  # noqa: E402
from campuscompass.corpus import CURATED, DIRECTORY, DOCS, MANUAL_CHUNKS  # noqa: E402
from campuscompass.engine import answer  # noqa: E402
from campuscompass.retrieval import search  # noqa: E402


def ask(message, history=None, style="detailed"):
    return chat(ChatRequest(message=message, history=history or [], style=style))


class CorpusTests(unittest.TestCase):
    def test_corpus_and_intents(self):
        self.assertEqual(len(CURATED), 139)
        self.assertEqual(len(DIRECTORY), 19)
        self.assertEqual(len({d["intent"] for d in DOCS}), 10)
        info = health()
        self.assertEqual(info["documents"], 158)
        self.assertEqual(info["manualSections"], 36)
        self.assertEqual(info["mode"], "knowledge-only")

    def test_manuals_are_read_and_chunked(self):
        manuals = {p.id.split("-")[0] for p in MANUAL_CHUNKS}
        self.assertEqual(manuals, {f"manual0{i}" for i in range(1, 8)})
        self.assertTrue(all(p.url.startswith("https://") and len(p.text.split()) > 60 for p in MANUAL_CHUNKS))

    def test_every_article_is_complete(self):
        for doc in DOCS:
            self.assertTrue(doc["url"].startswith("https://"), doc["id"])
            self.assertTrue(doc["passage"] and doc["shortAnswer"] and doc["answer"], doc["id"])


class ConversationTests(unittest.TestCase):
    def test_hold_clarification(self):
        result = ask("I have a hold")
        self.assertIn("financial", result["answer"].lower())
        self.assertEqual(result["topicId"], "registration_holds")

    def test_financial_followup_chain(self):
        history = [{"role": "assistant", "content": "Which type of hold?", "topicId": "registration_holds"}]
        result = ask("It says financial", history)
        self.assertEqual(result["topicId"], "financial_hold")
        history.append({"role": "assistant", "content": result["answer"], "topicId": result["topicId"]})
        self.assertEqual(ask("I already paid", history)["topicId"], "payment_confirmation")

    def test_hold_still_there(self):
        history = [{"role": "assistant", "content": "Check the award and hold", "topicId": "scholarship_vs_balance"}]
        self.assertEqual(ask("What if the hold is still there?", history)["topicId"], "financial_hold")

    def test_followup_what_should_i_do(self):
        history = [{"role": "assistant", "content": "See your registration steps", "topicId": "registration"}]
        self.assertIn("registration", ask("What should I do?", history)["answer"].lower())

    def test_ambiguous_without_context(self):
        self.assertIn("what situation", ask("what should i do")["answer"].lower())

    def test_feedback(self):
        history = [{"role": "assistant", "content": "Review payment posting", "topicId": "financial_hold"}]
        self.assertIn("more simply", ask("you are confusing", history)["answer"].lower())

    def test_contextual_followups(self):
        reg = [{"role": "user", "content": "How do I register for classes?"}, {"role": "assistant", "content": "Use the HUB."}]
        held = ask("What if I have a hold?", reg)
        self.assertEqual(held["topicId"], "registration_holds")
        self.assertIn("To-Do List", held["answer"])
        grad = [{"role": "user", "content": "I want to graduate"}, {"role": "assistant", "content": "Apply in the HUB", "topicId": "graduation"}]
        self.assertEqual(ask("What if it is denied?", grad)["topicId"], "graduation_status")
        wait = [{"role": "user", "content": "What if a class is full?"}, {"role": "assistant", "content": "Waitlist", "topicId": "waitlist"}]
        self.assertEqual(ask("How do I know I really got in?", wait)["topicId"], "enrollment_confirmation")


class AnswerQualityTests(unittest.TestCase):
    def test_registration_is_detailed_and_sourced(self):
        result = ask("How do I register for classes?")
        self.assertEqual(result["topicId"], "registration")
        for phrase in ("Schedule Planner", "Validate Schedule", "shopping cart"):
            self.assertIn(phrase, result["answer"])
        self.assertGreaterEqual(len(result["answer"].split()), 110)
        self.assertTrue(result["sources"])

    def test_styles_change_shape(self):
        full = ask("How do I register for classes?")["answer"]
        quick = ask("How do I register for classes?", style="concise")["answer"]
        checklist = ask("How do I register for classes?", style="checklist")["answer"]
        self.assertLess(len(quick), len(full))
        self.assertIn("☐", checklist)

    def test_compound_aid_and_hold(self):
        result = ask("My scholarship is missing and I have a registration hold. What do I do?")
        self.assertEqual(result["topicId"], "scholarship_vs_balance")
        self.assertIn("two separate things", result["answer"])
        self.assertIn("Bursar", result["answer"])
        self.assertGreaterEqual(len(result["sources"]), 2)

    def test_opt_vs_cpt_cites_both(self):
        result = ask("Compare CPT vs OPT in detail")
        self.assertEqual(result["topicId"], "opt_vs_cpt")
        urls = " ".join(s["url"] for s in result["sources"])
        self.assertGreaterEqual(len(result["sources"]), 2, urls)

    def test_training_processes(self):
        self.assertIn("I-20", ask("How do I apply for CPT for an internship?")["answer"])
        opt = ask("What is the OPT application process?")["answer"]
        self.assertIn("USCIS", opt)
        self.assertIn("EAD", opt)

    def test_conflicting_dates_flagged(self):
        self.assertIn("discrepancy", ask("When is the deadline for May 2027 graduation?")["answer"])

    def test_private_lookup_is_honest(self):
        self.assertIn("can't see your student account", ask("What is my GPA?")["answer"])

    def test_study_and_career(self):
        self.assertEqual(ask("Explain active recall and spaced repetition")["topicId"], "study_methods")
        resume = ask("How should I improve my internship resume?")
        self.assertEqual(resume["topicId"], "resume")
        self.assertTrue(any("nyit.edu" in s["url"] for s in resume["sources"]), "career answers should point to NYIT")

    def test_unknown_subjects_fall_back_honestly(self):
        for q in ("How do I cook pasta with mushrooms?", "Who won the Super Bowl?", "xylophone quasars"):
            result = ask(q)
            self.assertEqual(result["intent"], "fallback", q)
            self.assertEqual(result["sources"], [])
            self.assertIn("won't guess", result["answer"])

    def test_handbook_sections_answer_when_no_article_fits(self):
        hits = search("Flywire TransferMate 529 college savings plan", k=3)
        self.assertTrue(any(p.kind == "manual" for p, _ in hits))


class ReviewBugTests(unittest.TestCase):
    """The exact failures listed in the code review."""

    def test_paid_is_not_aid(self):
        result = ask("I paid my bill but I still have a registration hold")
        self.assertEqual(result["topicId"], "payment_confirmation")
        self.assertNotIn("scholarship", result["answer"].split("\n")[0].lower())
        self.assertIn("Bursar", result["answer"])

    def test_password_reset_is_answered(self):
        result = ask("How do I reset my NYIT password")
        self.assertEqual(result["topicId"], "it_support")
        self.assertIn("pwreset", result["answer"])

    def test_office_email_is_not_refused(self):
        self.assertNotEqual(ask("Is registrar@nyit.edu the right email?")["intent"], "out-of-scope")
        self.assertNotEqual(ask("I emailed graduation@nyit.edu, what next?")["intent"], "out-of-scope")

    def test_counseling_route(self):
        result = ask("I need mental health counseling")
        self.assertEqual(result["topicId"], "counseling_wellness")
        self.assertIn("988", result["answer"])

    def test_transfer_class(self):
        self.assertEqual(ask("Can I take a class at another college and transfer it")["topicId"], "transfer_credit")

    def test_tuition_rate_is_honest(self):
        result = ask("What is the tuition cost per credit")
        self.assertEqual(result["topicId"], "tuition_rates")
        self.assertIn("$1,610", result["answer"])
        self.assertIn("can't quote a dollar amount for your own bill", result["answer"])

    def test_grade_not_posted_has_no_privacy_preamble(self):
        result = ask("My professor hasn't posted my grade")
        self.assertEqual(result["topicId"], "grades")
        self.assertNotIn("can't see your student account", result["answer"])

    def test_dean_grade_appeal_not_interview_tips(self):
        self.assertEqual(ask("Interview with the dean about my grade appeal")["topicId"], "grade_appeal")

    def test_start_a_club_not_presentation(self):
        self.assertEqual(ask("how do I start a student club")["topicId"], "clubs_engagement")

    def test_previously_uncovered_topics(self):
        cases = {
            "How do I apply for housing?": "housing", "How do I get a parking permit?": "parking_id",
            "Where do I get my student ID card?": "onecard_id", "Where can I print on campus?": "it_support",
            "How do I get disability accommodations?": "accessibility_services", "Who handles Title IX?": "title_ix",
            "Can I take a leave of absence?": "academic_policies", "How do I get an incomplete grade?": "academic_policies",
            "What happens if I'm on academic probation?": "academic_policies", "How do I add a minor?": "major_minor",
            "Is there tutoring for calculus?": "tutoring_contacts", "How do I apply to NYIT?": "apply_undergrad",
        }
        for question, expected in cases.items():
            self.assertEqual(ask(question)["topicId"], expected, question)


if __name__ == "__main__":
    unittest.main()


class ApiTokenTests(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        from main import app
        self.client = TestClient(app)

    def tearDown(self):
        os.environ.pop("CAMPUSCOMPASS_API_TOKEN", None)

    def test_no_token_configured_means_open(self):
        os.environ.pop("CAMPUSCOMPASS_API_TOKEN", None)
        self.assertEqual(self.client.post("/chat", json={"message": "How do I reset my password?"}).status_code, 200)

    def test_token_required_for_chat_only(self):
        os.environ["CAMPUSCOMPASS_API_TOKEN"] = "s3cret"
        self.assertEqual(self.client.post("/chat", json={"message": "hi"}).status_code, 401)
        self.assertEqual(self.client.post("/chat", json={"message": "hi"},
                                          headers={"X-CampusCompass-Token": "wrong"}).status_code, 401)
        ok = self.client.post("/chat", json={"message": "How do I reset my password?"},
                              headers={"X-CampusCompass-Token": "s3cret"})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(self.client.get("/health").status_code, 200)
