# CampusCompass Python API

The single answer engine behind the CampusCompass website and the Colab notebook. See the root `README.md` for the full picture.

## Layout

```
main.py                     FastAPI app: GET /health, POST /chat
campuscompass/
  corpus.py                 loads articles, office guides and chunks the 7 handbooks (rag-documents/*.txt)
  safety.py                 crisis hand-off, private-data check, PII redaction, scope boundaries
  retrieval.py              routing rules, BM25, optional OpenAI embeddings (cached in .cache/)
  llm.py                    provider switch (Gemini / Groq / Ollama / OpenAI), grounded generation + grounding check,
                            plus the labelled general-knowledge fallback prompt
  general.py                general-knowledge tier: curated notes, math/units/date utilities
  engine.py                 the pipeline: safety -> conversation -> understanding -> confidence tiers -> answer
eval/                       labelled question sets and run_eval.py
tests/                      unit tests (no network; AI calls are mocked)
```

## Run

```bash
pip install -r requirements.txt
cp .env.example .env        # optional key; see comments inside
uvicorn main:app --reload --port 8000
```

Open http://127.0.0.1:8000/ for the RAG status page (mode, AI provider, whether a key is detected, knowledge counts), `/health` for the same as JSON, and `/docs` to try `/chat`.

## Confidence tiers (the course's "intelligent fallback")

Every question goes through safety and conversation handling first, then:

1. **Verified NYIT answer.** A routing rule, a strong article match (relevance >= 0.62 that also covers most of the
   question), or a handbook section >= 0.6. With a key the model writes a cited answer from these sources;
   unsupported dates, amounts or contacts send it back to the curated answer.
2. **Curated general knowledge.** If NYIT evidence is weak and the question isn't about NYIT services, the
   194 notes in `campuscompass-nextjs/data/general-knowledge.json` (college life, living in New York, AI/ML/NLP,
   business, science, math, history, geography, writing) and built-in utilities (percentages, arithmetic, unit
   conversion, today's date) answer it, labelled "General knowledge". Works with no key.
3. **AI general-knowledge fallback.** With a key, anything else gets a general answer from the model, labelled
   "AI · General knowledge". Any NYIT-specific detail in it must appear in the retrieved notes or it isn't shown.
   Without a key the bot says honestly that it won't guess.

There are no live web lookups: the course handout rules out unverified online content as a knowledge source.

## Settings (`.env`)

AI mode is optional and can be completely free. The engine talks to any of four providers through the
OpenAI-compatible API, chosen by which key you set (or `CAMPUSCOMPASS_LLM_PROVIDER`):

| Provider | Cost | Key | Default model |
|---|---|---|---|
| **Google Gemini** (recommended) | Free tier, no card | `GEMINI_API_KEY` from aistudio.google.com/apikey | `gemini-3.1-flash-lite` (fast; `gemini-3.5-flash` also free but slower) + `gemini-embedding-001` for semantic search |
| Groq | Free tier, no card | `GROQ_API_KEY` from console.groq.com/keys | `llama-3.3-70b-versatile` |
| Ollama | Free, runs on your computer | none; set `CAMPUSCOMPASS_LLM_PROVIDER=ollama` | `llama3.2` |
| OpenAI | Paid | `OPENAI_API_KEY` | `gpt-6-luna` |

| Variable | Default | Purpose |
|---|---|---|
| `CAMPUSCOMPASS_LLM_PROVIDER` | blank | `gemini`, `groq`, `ollama` or `openai`. Blank = first key found (Gemini, Groq, OpenAI). |
| `GEMINI_MODEL` / `GROQ_MODEL` / `OLLAMA_MODEL` / `OPENAI_MODEL` | see table | Model for that provider. `CAMPUSCOMPASS_LLM_MODEL` overrides any of them. |
| `CAMPUSCOMPASS_ENABLE_AI` | `true` | Set `false` to force source-backed mode even with a key. |
| `CAMPUSCOMPASS_ENABLE_EMBEDDINGS` | `true` | Semantic search (Gemini and OpenAI only). Set `false` for keyword search only. |

Free tiers have per-minute and per-day limits (shown in Google AI Studio). When a limit is hit, the call fails and
the bot shows its verified or curated answer instead. Free-tier Gemini prompts may be used by Google to improve
its products, so never put private student data in a question.

Errors from the model provider are logged with their type and the engine falls back to the verified answer, so the demo never breaks.

## Adding knowledge

- A new office or topic: add a card to `campuscompass-nextjs/data/campus-directory.json` (same fields as the other entries) and, if needed, a routing rule in `retrieval.py`.
- More detail on an existing process: edit the handbook `.txt` in `rag-documents/`; sections are split on `## ` headings and the `University reference:` line becomes the source link.
- A general-knowledge note: add an entry to `campuscompass-nextjs/data/general-knowledge.json` (`id`, `category`, `title`, `questions`, `keywords`, `answer`, optional `source`) and a row to `eval/general_questions.csv`.
- Then add questions to `eval/gold_questions.csv` and run `python eval/run_eval.py` and the tests.

See `SOURCE_GOVERNANCE.md` for answer-quality standards and the course handout boundaries.
