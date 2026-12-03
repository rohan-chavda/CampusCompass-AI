# CampusCompass Python API

This is a **read-only Python retrieval API** for the existing Next.js chatbot. It uses the **same 36 curated university articles** in `../campuscompass-nextjs/data/knowledge.json`, rather than copying another dataset. It makes no predictions and does not access private student records. This is an educational prototype, not an official university service.

## Windows setup (run from the repository root)

```powershell
cd python-api
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Check http://127.0.0.1:8000/docs and http://127.0.0.1:8000/health.

In a **second VS Code terminal**, start Next.js:

```powershell
cd campuscompass-nextjs
# One-time setup: copy .env.example to .env.local; add the line below
# PYTHON_API_URL=http://127.0.0.1:8000
npm.cmd install
npm.cmd run dev
```

Keep both terminal processes running. Open http://localhost:3000. The Next.js server proxies requests to Python only when `PYTHON_API_URL` is configured. If the Python API is unavailable, Next.js uses its original TypeScript answer engine and shows a fallback notice. No CORS configuration is needed because the browser only talks to Next.js.

## Architecture

- Browser -> `POST /api/chat` in Next.js -> Python `POST /chat`
- Python reads the existing university knowledge database and produces a grounded answer.
- Python status: `GET /health`; backend does not implement student login, university account changes, or private-record processing.
- No model training or fine-tuning. Local TF-IDF-style token relevance is computed at startup; human-authored answers remain intact.
- The **Next.js frontend is unchanged**. This API is an optional backend path.
- This initial integration covers the existing **36 campus knowledge articles**. The 11 general student-success guides in the separate Colab prototype are **not yet imported**; we will synchronize both corpora in a separate review.

The Python API should be accessible only locally for this phase. For public hosting, first add request authentication, durable rate limiting, verified knowledge updates, and security controls appropriate for an internet-facing service.

## Quick check

With the API running, open http://127.0.0.1:8000/docs, expand `POST /chat`, click **Try it out**, and use:

```json
{"message":"I have a hold","history":[],"style":"detailed"}
```

Then click Execute. The expected answer describes common hold types and asks which type appears on the student's account.
