# CampusCompass AI 5.0 — Next.js front end

**BUSA 730 • Practical AI • Next.js 16 + React 19 + TypeScript**

CampusCompass is an **independently built classroom prototype**, not an official New York Tech product. It explains university administration in plain English, gives procedural instructions, retains conversation context, and displays references for fact-checking.

**v5.0:** all answers now come from the Python API (one engine). See the root README for what changed.

**v4.0:** 36 curated procedural articles (previously 21), seven rewritten DOCX/TXT RAG manuals (2–4 pages each), scenario-aware routing, richer multi-office answer paths, improved follow-up memory, an interactive demo scenario section, and a three-way **In-depth / Quick / Checklist** control. These changes preserve the v3.1 visual design and eight core user intents.

## Run on Windows in VS Code — simplest approach

1. Double-click `RUN_DEMO_WINDOWS.bat` (it starts the Python API and the website), or do it by hand:
2. Start the Python API first (see `../python-api/README.md`), then open a second terminal in this folder.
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
Next.js (this folder): chat UI, topic cards, sources panel, rate limit
  ↓ POST /api/chat  {message, recent conversation, answer depth}
Python FastAPI (../python-api): the only answer engine
  1. safety: crisis hand-off (988 / 911 / Counseling / Title IX), private-data warning, scope boundaries
  2. conversation: greetings, "that's confusing", "what now?", hold clarification
  3. routing rules + hybrid retrieval over 47 articles, 18 office guides and the 7 handbooks (36 sections), then a general-knowledge tier (194 curated notes + AI fallback)
  4. with an OpenAI key: grounded answer with [n] citations, checked for unsupported dates/amounts/contacts
     without a key: curated answer, else the best handbook section, else "here's who can help"
```

The handbooks in `rag-documents/*.txt` are read and chunked by the Python API at startup, so editing them changes answers. With an OpenAI key, embeddings (`text-embedding-3-small`) are added to keyword search. Put the key in `python-api/.env`, never in this folder. The site needs the Python API running; see the root `README.md` for the two-terminal setup.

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

Run `npm.cmd test` and `npm.cmd run build` in VS Code to confirm your local environment.

Answer-quality tests (routing, safety, grounding, evaluation sets) live in `../python-api/tests`. This folder's tests cover the UI structure and the proxy that validates Python's replies. GitHub Actions runs both suites and `next build` on every pull request.

## Important limitations for your professor

- University policies can change; this is a reviewed snapshot, not live synchronization.
- Student records are unavailable; chatbot cannot access grades, finances or immigration status.
- Retrieved source text is curated and manually maintained.
- An OpenAI key adds optional response generation; without it, the bot uses prepared sourced responses.
- Routing accuracy is measured on labelled question sets in `python-api/eval/` (see the root README); there is no claim of time savings or reduced staffing burden.

Use this as an academic proof of concept rather than a production university service.
