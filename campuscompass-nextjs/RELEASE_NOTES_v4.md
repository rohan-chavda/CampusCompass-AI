# v4.0 Demo upgrade — December 2, 2026

## Added
- 15 student situation articles, 36 total.
- Case-specific answers for waitlists, prerequisites, award/billing reconciliation, parental payer permissions, degree audits, refunds, diploma conferral, enrollment verification, grade appeals and international travel preparation.
- Context-aware follow-up article routing with optional topic IDs in recent chat history.
- Multi-office scholarship/financial-hold guided answer with multiple references.
- Three user-selectable response depths (In-depth / Quick / Checklist).
- A set of four clickable demo scenarios on the home screen.
- Seven reviewed, original DOCX+TXT policy-style reference manuals and a presenter pitch guide.
- Expanded safety and coverage tests.

## Preserved
- Next.js 16 / React 19 / TypeScript.
- Original responsive dashboard, topic cards, search, navigation, dark mode, source panel and follow-up chips.
- Classroom restrictions: no predictions, private accounts, personalized financial/legal/clinical decisions, immigration adjudication, scraping or model training.

## Transparent technical notes
- Retrieval uses a **weighted lexical matching engine**, not vector embeddings.
- Without an OpenAI key, results are retrieved, scripted source-based explanations. With a key, the server may generate answers from retrieved passages.
- The knowledge store is a snapshot and needs manual revalidation; official university sources are authoritative.
- `npm.cmd test` passed 49 checks in the development environment; a full Next.js build requires local `npm install` because external npm registry is unavailable here.
