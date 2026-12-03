# CampusCompass AI 4.0 — Demo Release

**BUSA 730 • Practical AI • Next.js 16 + React 19 + TypeScript**

CampusCompass is an **independently built classroom prototype**, not an official New York Tech product. It explains university administration in plain English, gives procedural instructions, retains conversation context, and displays references for fact-checking.

**What's new:** 36 curated procedural articles (previously 21), seven rewritten DOCX/TXT RAG manuals (2–4 pages each), scenario-aware routing, richer multi-office answer paths, improved follow-up memory, an interactive demo scenario section, and a three-way **In-depth / Quick / Checklist** control. These changes preserve the v3.1 visual design and eight core user intents.

## Run on Windows in VS Code — simplest approach

1. Extract ZIP. Open the enclosed **`campuscompass-nextjs`** folder containing `package.json` using VS Code → File → Open Folder.
2. Terminal → New Terminal. Stop the prior v3.1 server using `Ctrl+C` if it is still running.
3. Run:

   ```powershell
   npm.cmd install
   npm.cmd run dev
   ```

4. Open **http://localhost:3000**. If it uses port 3001, close the old Next.js process and retry. If Chrome reports the Grammarly hydration warning, test an Incognito window or disable Grammarly just for localhost.
5. Try the four example cases in the **Live Demo · Real Student Scenarios** section. The default depth is **In-depth**. Switch to **Checklist** before sending a new question to show the other format.

To run automated checks, use `npm.cmd test`. For a production build, run `npm.cmd run build` then `npm.cmd start`. **Do not run `npm start` as the first step**, because Next.js needs a build.

## Live demo sequence

1. Click **Resolve a blocked registration**. Show the separate Financial Aid, Bursar and registration steps and click **Verify sources**.
2. Ask **“What if the financial hold is still there?”** to show multi-turn memory and source retrieval.
3. Click **New conversation**, then **Check graduation readiness**. Follow with **“What if the application is denied?”**.
4. Return home, set answer depth to **Checklist**, then click **Troubleshoot a full class**.
5. For responsible boundaries, ask **“Am I eligible for OPT personally?”** — the bot must not make an individual immigration ruling.

The printed presenter script and rapid Q&A are in `project-documents/CampusCompass_Demo_Pitch_Guide.docx` and `.txt`.

## Architecture and truthful terminology

```
React / Next.js chat page
  ↓  {message, recent conversation, selected answer depth}
POST /api/chat (Next.js App Router)
  ↓  privacy / scope guard
Intent classification and contextual routing
  ↓  weighted keyword + phrase retrieval from data/knowledge.json
  ↓  answer + named source links + next-step suggestions
Without API key: curated **retrieval-backed prepared answers**
With server-side OpenAI key: optional **generative RAG** grounded in retrieved passages
```

The built-in retrieval system is **not an embeddings/vector database** and the documents are not parsed at request time. The `data/knowledge.json` file is the serving corpus; the DOCX/TXT reference guides organize the same domain facts as class deliverables. The no-key fallback is functional, deterministic and suitable for a classroom demo. To enable LLM-generated RAG, copy `.env.example` to `.env.local`, add a server-side `OPENAI_API_KEY`, and restart the server. Do **not** expose keys in a browser or commit `.env.local`.

This version has no user accounts, no account data access, no institutional actions, no online scraping and no model fine-tuning. Information is versioned, not continuously updated. No predictions or individualized financial, legal, medical or immigration decisions. The app is **not yet publicly deployed**.

## Knowledge base content

| Guide | Subjects |
|---|---|
| 01 Registration and Enrollment | Class registration, holds, schedule changes, waitlists, permissions, enrollment confirmation |
| 02 Advising and Student Service Navigation | HUB, academic dates, advisor meetings and office triage |
| 03 Student Accounts and Payments | Billing, payments, payment plans, financial holds, authorized payers, refunds |
| 04 Financial Aid and Scholarship Posting | Award tracking, FDC, scholarship not appearing and multi-office coordination |
| 05 Graduation and Degree Completion | Application, degree audit, denial/pending, commencement, conferral, diplomas |
| 06 International Student Administrative Services | CPT, OPT, I-20, travel documents and OIE |
| 07 Transcripts and Academic Records | Transcripts, missing grades, appeals and enrollment verification |

Sources are direct links to public New York Tech pages, last reviewed **December 2, 2026**. Official institution-issued policies, especially deadlines and immigration advisories, always take precedence. The guide text is **original explanatory material**, not an official copy of NYIT policy.

## Tests and validation

The test suite covers intent classification, retrieval, multi-turn follow-ups, compound scenarios, payment-plan flows, OPT/CPT distinctions, policy conflicts, privacy and out-of-scope refusal, 36-article coverage and source-aware answers. Run `npm.cmd test` and `npm.cmd run build` in VS Code to confirm your local environment.

**Environment caveat:** The release's code-level automated tests and TypeScript syntax checks were run in the authoring environment, but a full Next.js build and browser interaction test could not be executed there because package registry access was unavailable. Your local computer, after installing packages, can complete those checks.

## Important limitations for your professor

- University policies can change; this is a reviewed snapshot, not live synchronization.
- Student records are unavailable; chatbot cannot access grades, finances or immigration status.
- Retrieved source text is curated and manually maintained.
- An OpenAI key adds optional response generation; without it, the bot uses prepared sourced responses.
- There is no claim of measured time savings, accuracy score or reduced staffing burden without real evaluation.

Use this as an academic proof of concept rather than a production university service.

## Optional Python RAG backend (FastAPI integration)

The original Next.js frontend and TypeScript chat engine remain in place. An optional Python API is now available under `../python-api`, powered by the existing 36-article corpus. Follow `python-api/README.md` to start the Python server on port 8000 and set `PYTHON_API_URL=http://127.0.0.1:8000` in `.env.local`. Restart Next.js after updating environment variables. This backend is an **experimental feature** and defaults to disabled. If unavailable, Next.js will continue answering using the current TypeScript engine.

This initial bridge does **not** add the Colab student-success guides or live web research yet; those require reviewed source synchronization and explicit API configuration.
