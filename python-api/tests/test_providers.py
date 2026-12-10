"""Free and paid model providers: selection from env vars and the Chat Completions path (no network)."""
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from campuscompass import engine, llm, retrieval  # noqa: E402

CLEAN = {k: "" for k in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "CAMPUSCOMPASS_LLM_PROVIDER",
                         "CAMPUSCOMPASS_LLM_MODEL", "GEMINI_MODEL", "GROQ_MODEL", "OLLAMA_MODEL", "OPENAI_MODEL")}
CLEAN["CAMPUSCOMPASS_ENABLE_AI"] = "true"  # eval/run_eval.py turns AI off for the whole test process


def env(**values):
    return mock.patch.dict(os.environ, {**CLEAN, **values})


class ProviderSelectionTests(unittest.TestCase):
    def test_no_key_means_free_source_backed_mode(self):
        with env():
            self.assertIsNone(llm.provider())
            self.assertFalse(llm.ai_enabled())
            self.assertFalse(retrieval.embeddings_enabled())

    def test_gemini_key_alone_turns_on_free_gemini(self):
        with env(GEMINI_API_KEY="test-key"):
            self.assertEqual(llm.provider(), "gemini")
            self.assertTrue(llm.ai_enabled())
            self.assertEqual(llm.model_name(), "gemini-3.1-flash-lite")
            self.assertEqual(llm.embedding_model(), "gemini-embedding-001")
            self.assertIn("generativelanguage.googleapis.com", str(llm.client().base_url))

    def test_gemini_is_preferred_over_paid_openai(self):
        with env(GEMINI_API_KEY="g", OPENAI_API_KEY="o"):
            self.assertEqual(llm.provider(), "gemini")

    def test_groq_and_ollama(self):
        with env(GROQ_API_KEY="k"):
            self.assertEqual((llm.provider(), llm.model_name()), ("groq", "llama-3.3-70b-versatile"))
            self.assertIsNone(llm.embedding_model())
        with env(CAMPUSCOMPASS_LLM_PROVIDER="ollama", OLLAMA_MODEL="qwen3"):
            self.assertEqual((llm.provider(), llm.model_name()), ("ollama", "qwen3"))
            self.assertIn("11434", str(llm.client().base_url))

    def test_explicit_provider_without_its_key_stays_off(self):
        with env(CAMPUSCOMPASS_LLM_PROVIDER="groq", GEMINI_API_KEY="g"):
            self.assertIsNone(llm.provider())

    def test_model_override(self):
        with env(GEMINI_API_KEY="k", GEMINI_MODEL="gemini-3.5-flash"):
            self.assertEqual(llm.model_name(), "gemini-3.5-flash")


class ChatCompletionsPathTests(unittest.TestCase):
    def test_gemini_general_answer_end_to_end(self):
        fake = mock.MagicMock()
        fake.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="The Eiffel Tower is about 330 meters tall."))])
        with env(GEMINI_API_KEY="k", CAMPUSCOMPASS_ENABLE_EMBEDDINGS="false"), \
                mock.patch.object(llm, "client", return_value=fake):
            result = engine.answer("how tall is the eiffel tower", [])
        self.assertEqual(result["mode"], "ai-general")
        self.assertIn("330", result["answer"])
        kwargs = fake.chat.completions.create.call_args.kwargs
        self.assertEqual(kwargs["model"], "gemini-3.1-flash-lite")
        self.assertEqual(kwargs["messages"][0]["role"], "system")
        fake.responses.create.assert_not_called()

    def test_provider_error_falls_back_quietly(self):
        fake = mock.MagicMock()
        fake.chat.completions.create.side_effect = RuntimeError("429 quota")
        with env(GEMINI_API_KEY="k", CAMPUSCOMPASS_ENABLE_EMBEDDINGS="false"), \
                mock.patch.object(llm, "client", return_value=fake):
            result = engine.answer("what is the capital of France", [])
        self.assertEqual(result["mode"], "general")
        self.assertIn("Paris", result["answer"])


class EmbeddingPacingTests(unittest.TestCase):
    def test_free_tier_rate_limit_is_waited_out(self):
        calls = []

        class RateLimited(Exception):
            status_code = 429

        def fake_embed(texts, timeout=60.0):
            calls.append(len(texts))
            if len(calls) == 2:
                raise RateLimited("429 Quota exceeded ... Please retry in 1.5s.")
            return [[0.1] for _ in texts]
        with env(GEMINI_API_KEY="k", CAMPUSCOMPASS_EMBED_PAUSE="0"), \
                mock.patch.object(retrieval, "_embed", side_effect=fake_embed), \
                mock.patch.object(retrieval.time, "sleep") as sleep:
            vectors = retrieval._embed_paced(["t"] * 70)
        self.assertEqual(len(vectors), 70)
        self.assertEqual(calls, [30, 30, 30, 10])  # free-tier batches of 30; the rate-limited batch is retried
        sleep.assert_called_once_with(3.5)

    def test_other_errors_are_not_retried(self):
        with env(GEMINI_API_KEY="k"), mock.patch.object(retrieval, "_embed", side_effect=ValueError("bad key")):
            with self.assertRaises(ValueError):
                retrieval._embed_paced(["t"])


class StatusPageTests(unittest.TestCase):
    def test_root_page_shows_rag_status_without_secrets(self):
        import main
        with env(GEMINI_API_KEY="secret-test-key-123", CAMPUSCOMPASS_ENABLE_EMBEDDINGS="false"):
            page = main.status_page()
        self.assertIn("AI + RAG ready", page)
        self.assertIn("gemini", page)
        self.assertIn("Gemini: yes", page)
        self.assertNotIn("secret-test-key-123", page)
        with env():
            page = main.status_page()
        self.assertIn("Source-backed mode", page)
        self.assertIn("General-knowledge notes", page)


if __name__ == "__main__":
    unittest.main()


class CitationFormatTests(unittest.TestCase):
    def test_grouped_citations_are_split(self):
        from campuscompass import llm as _llm
        self.assertEqual(_llm.normalize_citations("Pay online [2, 5]. Done [1,3]."), "Pay online [2][5]. Done [1][3].")
        self.assertEqual(_llm.cited_numbers("See [2, 5] and [1]."), [1, 2, 5])
