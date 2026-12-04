# CampusCompass Python API

The single answer engine behind the CampusCompass website and the Colab notebook. See the root `README.md` for the full picture.

## Layout

```
main.py                     FastAPI app: GET /health, POST /chat
campuscompass/
  corpus.py                 loads articles, office guides and chunks the 7 handbooks (rag-documents/*.txt)
  safety.py                 crisis hand-off, private-data check, PII redaction, scope boundaries
  retrieval.py              routing rules, BM25, optional OpenAI embeddings (cached in .cache/)
  llm.py                    grounded generation (OpenAI Responses API, store=false) + grounding check
  engine.py                 the pipeline: safety -> conversation -> understanding -> answer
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
- Then add questions to `eval/gold_questions.csv` and run `python eval/run_eval.py` and the tests.

See `SOURCE_GOVERNANCE.md` for answer-quality standards and the course handout boundaries.
