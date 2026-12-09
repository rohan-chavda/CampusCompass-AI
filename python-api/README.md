# CampusCompass Python API

The single answer engine behind the CampusCompass website and the Colab notebook. See the root `README.md` for the full picture.

## Layout

```
main.py                     FastAPI app: GET /health, POST /chat
campuscompass/
  corpus.py                 loads articles, office guides and chunks the 7 handbooks (rag-documents/*.txt)
  safety.py                 crisis hand-off, private-data check, PII redaction, scope boundaries
  retrieval.py              routing rules, BM25, optional OpenAI embeddings (cached in .cache/)
  llm.py                    grounded generation (OpenAI Responses API, store=false) + grounding check,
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

Open http://127.0.0.1:8000/docs to try `/chat`, and `/health` to see the mode, model and corpus counts.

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

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | blank | Turns on AI answers and semantic search. Leave blank for free mode. |
| `OPENAI_MODEL` | `gpt-6-luna` | Small, low-cost model. `gpt-4.1-mini` is deprecated (shutdown Jan 14, 2027). |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Embeddings for hybrid search. |
| `CAMPUSCOMPASS_ENABLE_AI` | `true` | Set `false` to force source-backed mode even with a key. |
| `CAMPUSCOMPASS_ENABLE_EMBEDDINGS` | `true` | Set `false` to use keyword search only. |

Errors from OpenAI are logged with their type and the engine falls back to the verified answer, so the demo never breaks.

## Adding knowledge

- A new office or topic: add a card to `campuscompass-nextjs/data/campus-directory.json` (same fields as the other entries) and, if needed, a routing rule in `retrieval.py`.
- More detail on an existing process: edit the handbook `.txt` in `rag-documents/`; sections are split on `## ` headings and the `University reference:` line becomes the source link.
- A general-knowledge note: add an entry to `campuscompass-nextjs/data/general-knowledge.json` (`id`, `category`, `title`, `questions`, `keywords`, `answer`, optional `source`) and a row to `eval/general_questions.csv`.
- Then add questions to `eval/gold_questions.csv` and run `python eval/run_eval.py` and the tests.

See `SOURCE_GOVERNANCE.md` for answer-quality standards and the course handout boundaries.
