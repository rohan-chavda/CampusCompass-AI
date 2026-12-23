# CampusCompass AI

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/rohan-chavda/CampusCompass-AI?quickstart=1)
[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/rohan-chavda/CampusCompass-AI/blob/main/notebooks/CampusCompass_Colab.ipynb)

An AI student-services guide for New York Tech (NYIT) students, built for BUSA 730 (Practical AI). It is an independent classroom prototype, not an official NYIT service, and it cannot see any student's records.

| Layer | Folder | Job |
|---|---|---|
| **Next.js** (UX/UI) | `campuscompass-nextjs/` | Chat interface, topic cards, sources panel, answer depth. Proxies `/api/chat` to Python. |
| **Python / FastAPI** (AI) | `python-api/` | The only answer engine: safety, routing, hybrid retrieval, grounded LLM, evaluation. |
| **Google Colab** (team) | `notebooks/CampusCompass_Colab.ipynb` | Runs the same engine for testing, evaluation and experiments. |
| **Knowledge base** | `campuscompass-nextjs/data/`, `rag-documents/` | 139 curated articles (92 of them in `nyit-guides.json`, written from official nyit.edu, policy and catalog pages), 19 "where to go" office cards, 7 handbooks (36 sections), 194 general-knowledge notes. |

## How a question is answered

1. **Safety first.** Self-harm, assault, stalking or emergencies get an immediate hand-off (988, 911, Counseling & Wellness, Campus Security, Title IX). This never goes to the model.
2. **Privacy.** Passwords, SSNs, card numbers and ID *values* are refused; asking *about* them ("how do I reset my password?") is answered. Personal emails and phone numbers are redacted before anything is sent to the AI model; `@nyit.edu` office addresses are kept.
3. **Scope.** No grade/aid/visa predictions, no personal medical, legal, financial or immigration rulings, per the course handout. The bot explains the process and the deciding office instead.
4. **Understanding.** Follow-up context ("what if it's denied?"), word-boundary routing rules for common scenarios, and hybrid search (BM25, plus Gemini or OpenAI embeddings when a key is set) over articles, office guides and every handbook section.
5. **Answering.**
   - *With an AI key (free Gemini, free Groq, local Ollama or paid OpenAI):* the model answers from the retrieved sources and cites them as [1], [2]. NYIT facts must come from the sources; general study or career advice is allowed and labelled. If the answer contains a date, dollar amount, phone, email or URL that isn't in the sources, it is discarded and the verified answer is shown instead.
   - *Without a key (free):* the curated article, else the most relevant handbook section, else an honest "I don't have verified information; here's who can help."
   - *Not an NYIT question:* curated general-knowledge notes and quick utilities (math, units, date); with a key, a labelled AI general-knowledge answer.

## Run it locally (two terminals)

```bash
# 1. Python answer service
cd python-api
python -m venv .venv && source .venv/bin/activate     # Windows: py -m venv .venv; .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # optional: paste a free GEMINI_API_KEY for AI mode
uvicorn main:app --reload --port 8000

# 2. Website
cd campuscompass-nextjs
npm install
npm run dev                                            # http://localhost:3000
```

On Windows, `campuscompass-nextjs/RUN_DEMO_WINDOWS.bat` starts both. The site reads `PYTHON_API_URL` (default `http://127.0.0.1:8000`).

## Quality checks

```bash
cd python-api && python -m unittest discover -s tests && python eval/run_eval.py
cd campuscompass-nextjs && npm test && npm run lint && npm run build
```

Routing accuracy without AI (December 4, 2026):

| Set | Questions | Accuracy |
|---|---|---|
| `eval/gold_questions.csv` (used while tuning) | 85 | 100% |
| `eval/holdout_questions.csv` (written separately) | 40 | 75% before tuning, 97.5% after |

The holdout number before tuning is the honest estimate for brand-new phrasing; the gap is why AI mode adds embeddings and lets the model compose from several sources. Add real classmates' questions to both files over time.

## Try it without installing anything

- **GitHub Codespaces** (button above): opens the code in VS Code in your browser and starts both the website and the Python API automatically. See [CODESPACES.md](CODESPACES.md).
- **Google Colab** (button above): runs the Python engine in a notebook.

## Deploying

Free public deployment: the Next.js site on Vercel and the Python API on Render (`render.yaml`). Step-by-step guide: [DEPLOY.md](DEPLOY.md).

## Limits to state in the pitch

- University information is a reviewed snapshot (December 2026), not a live feed; the model is told today's date and asked to flag passed dates.
- Guides are written in our own words from official NYIT pages, each with its source link and review date. They are not page dumps, and nothing is fetched live. Phone numbers, fees and dates should be re-checked each term.
- To add a topic, edit `campuscompass-nextjs/data/nyit-guides.json` (each guide lists its own questions and optional `routes`). Dates and the closure notice on the home page live in `data/campus-dates.json`.
- FERPA: the bot uses only public procedures and never connects to Student Service HUB data. Showing grades, holds or balances would need NYIT SSO, a vendor data agreement, audit logging and a records-office review.
