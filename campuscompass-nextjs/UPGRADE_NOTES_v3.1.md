# CampusCompass AI — 3.1 upgrade summary

- Source-backed answers expanded from one-line redirects to detailed guidance (21 articles).
- Added topic-specific retrieval, follow-up context and tuition/aid/registrar process handling.
- Changed optional OpenAI model prompt to aim for 120–220-word sourced answers where supported.
- React chat uses markdown-lite, safe text rendering, section headings, checklists and collapsed citations.
- Rebuilt 4 Word and text reference manuals based on source-reviewed New York Tech information.
- Identified and documented an official-site disagreement on 2027 graduation application deadlines.
- All project files are Next.js/React/TypeScript. No need to re-use old vanilla JS folder.
- Test with `npm.cmd run dev` on Windows and `npm.cmd test` for automated validations.
- Runtime reads `data/knowledge.json`, not DOCX files directly. Keep structured JSON and human-readable manuals synchronized.
- AI-generated answer mode remains optional and requires a server-side `OPENAI_API_KEY`; without it the 21 curated responses still work.
- Not an official NYIT service; cannot access records or approve requests.
