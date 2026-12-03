# CampusCompass AI — Conversational Python RAG Backend

This is the Python backend for the existing CampusCompass Next.js website. It uses **47 curated documents across 10 intents**: 36 campus-service articles and 11 study/research/career guides. The university guides are independent explanations based on public New York Tech pages; they are **not** official policy documents.

This is a classroom demonstration. No prediction models, medical/legal/financial advice, personalized immigration decisions, student IDs or private student records.

## Update the existing project (Windows / VS Code)

From your repository root, while already on `feat/python-fastapi-bridge-20261202`:

```powershell
git pull origin feat/python-fastapi-bridge-20261202
cd python-api
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

If `.venv` does not exist yet, create it once with `py -m venv .venv`.

In a **second terminal**, from the repository root:

```powershell
cd campuscompass-nextjs
npm.cmd install
npm.cmd run dev
```

Add `PYTHON_API_URL=http://127.0.0.1:8000` to `campuscompass-nextjs/.env.local` and restart Next.js after changing it. The browser talks only to Next.js; Next.js safely proxies to local Python and uses its TypeScript answers if Python is down.

Open [the website](http://localhost:3000), [Python API docs](http://127.0.0.1:8000/docs), and [Python API status](http://127.0.0.1:8000/health).

## Two answer modes

**Curated mode (default, free, no key):** A TF-IDF-based document retrieval engine with high-priority rules for student scenarios, prepared university procedure explanations, 11 additional student-success guides, short follow-up context, feedback handling, and relevant source links. This is not a general ChatGPT-equivalent language model.

**AI + RAG mode (optional, paid API):** A server-side OpenAI Responses API model uses up to three retrieved reference passages and recent non-sensitive conversation turns to generate natural-language answers. University-specific facts must be supported by the curated materials. The model has no access to private university records or personalized decisions. It can still make mistakes; source verification remains important.

To enable AI generation:

1. Copy `python-api/.env.example` to `python-api/.env`.
2. Put your own API key into **that file only**: `OPENAI_API_KEY=...`. Use an API-enabled model name your OpenAI account can access.
3. Keep `CAMPUSCOMPASS_ENABLE_AI=true`, and restart Python.
4. Verify the response `mode` changes to `ai-rag` in `POST /chat`, or visit `GET /health`.

**Security:** Do not put the API key into client-side React components, share it with teammates, paste it in messages, or commit it. The Python .gitignore excludes `.env`. API calls cost money separately from a ChatGPT subscription.

If no key is configured, if the optional SDK fails, or if the model is unavailable, the API falls back to curated responses. This is deliberate for a stable classroom demo.

## Try the conversation tests

Ask these **in one chat**:

1. `I have a hold`
2. `It says financial`
3. `I already paid`
4. `What should I do now?`
5. `You are confusing`

Then start a fresh chat and ask:
- `My scholarship is missing and I have a registration hold. What should I do?`
- `Explain active recall and spaced repetition with an example.`
- `How do I prepare for an internship interview?`

Run regression checks:

```powershell
# From the repository root
.\python-api\.venv\Scripts\python.exe -m unittest discover -s python-api/tests -v
cd campuscompass-nextjs
npm.cmd test
npm.cmd run lint
npm.cmd run build
```

GitHub Actions also runs Python tests and a Next.js build for this branch.

## Source governance and limitations

- University article serving data: `campuscompass-nextjs/data/knowledge.json`.
- General student-success article serving data: `campuscompass-nextjs/data/student-guides.json`.
- Python reads those shared files. No unsupervised scraping.
- Original DOCX/TXT campus RAG manuals: `campuscompass-nextjs/rag-documents/`.
- University information is a reviewed snapshot, not a live university database.
- The AI instructions prohibit fabricated fees, deadlines, eligibility, institutional approvals, and made-up citations.
- No training/fine-tuning on historical or personal data; no predictions and no direct actions on student accounts.
- **Live web search is not part of this local Python integration.** It would require a separate verified-source workflow and review.

Only bind this demo service to `127.0.0.1` for now. Public deployment requires rate limiting, authentication, API usage controls, and more robust input/privacy safeguards.

See `SOURCE_GOVERNANCE.md` for answer-quality standards and handout compliance.
