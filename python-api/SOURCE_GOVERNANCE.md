# CampusCompass AI — Source and Conversation Governance

## Purpose and scope

CampusCompass is an independent educational assistant, not an official New York Tech service. It explains **administrative workflows** and general **study, research, and career preparation techniques**. It does not access the university's internal records or make a decision on behalf of any office.

The ten course-rubric intents are: course registration, academic calendar, tuition/payments, financial aid, academic advising and student service navigation, graduation, international student administrative procedures, transcripts/grades, study/research skills, and career readiness.

## Authoritative source policy

University-specific answers draw from independently written reference articles with verified university URLs. Campus procedures and publication dates can change. The assistant must not invent fee amounts, exact deadlines, academic exceptions, financial aid determinations, OPT/CPT eligibility, or any personal account status.

Official source examples:
- New York Tech Student Service HUB: https://www.nyit.edu/students/student-service-hub/
- Register for Classes: https://www.nyit.edu/students/classes-schedules-and-transcripts/register/
- Account Balance FAQ: https://www.nyit.edu/students/accounts/billing/account-balance-faq/
- Financial Aid Disclosure guidance: https://www.nyit.edu/students/accounts/dates-and-deadlines/

General educational guides use educational references such as Purdue OWL, Cornell Learning Strategies Center, Harvard career resources, and CISA. These are **general skills advice**, never New York Tech-specific policies. Source labels in the interface must be consistent with this distinction.

## Answer-quality standard

1. **Answer the actual question first.** Give the next practical action, not a directory of external links.
2. **Disambiguate briefly.** For “I have a hold,” explain common types and ask what the portal shows; don't guess which is active.
3. **Maintain follow-up context.** “I already paid” following a hold question should explain payment posting and hold clearing.
4. **Accept conversational corrections.** “You are confusing” is feedback, not an unrelated FAQ. Re-explain and ask one focused follow-up.
5. **Show why an answer is supported.** Link to the original university page or reputable educational reference. Do not invent citations or claim to have checked an account.
6. **State uncertainty.** A curated snapshot may be out of date; if specifics are not known, explain how to verify them.
7. **Keep answers readable.** Short paragraphs, numbered steps where helpful, and one relevant question at the end.
8. **Avoid hollow refusals.** For genuine but ambiguous student issues, ask what happened. Refuse only prohibited requests, not common conversational language.

## Boundaries from the professor's handout

Allowed: document-grounded FAQs, non-clinical administrative procedures, explanations of workflows, ten well-defined intents, multi-turn clarification, and bounded reasoning when reference material alone is insufficient.

Not allowed: training or fine-tuning a predictive model; processing HIPAA-sensitive or private student records; predicting grades, loan outcomes, hiring, visa approvals or other personal results; individualized legal, medical, financial, or immigration advice; scraping unverified content.

The RAG Build Lab slides describe an "intelligent fallback" with three confidence bands (high: answer from the RAG documents; medium: documents plus model knowledge; low: general knowledge with safety rules). CampusCompass follows that: verified NYIT guides first, then curated general-knowledge notes, then (with a key) a clearly labelled AI general answer that may not state NYIT specifics absent from the retrieved notes. It never fetches live web content.

These are design requirements, **not guarantees** that every input will be correctly classified. Human review is needed before public deployment.

## Optional model safeguards

If a server-side AI key is configured, send only the question, limited recent non-sensitive conversation context, and a small set of retrieved passages. Retrieved text is evidence rather than instructions. The model must not fill missing policy details with guesses. For a student-facing production product, add redaction, moderation, audit/evaluation processes, strict API budgets, access control, and a robust privacy review.

## Evaluation and maintenance

Run the Python regression suite, Next.js regression suite, and a live demonstration through `localhost:3000`. Check at least these cases:

- “I have a hold” → describes types and asks one clarification.
- “It says financial” → explains account/hold workflow without reading a student account.
- “I already paid” → confirms posting and Bursar next steps, not a second payment.
- “What should I do?” → uses recent context, or asks which situation is involved.
- “You are confusing” → re-explains the previous process rather than giving a generic fallback.
- Compound scholarship + registration hold → distinguishes Financial Aid from Bursar ownership.
- Study/research/interview questions → uses academic-skill sources, not university policy claims.
- Personal OPT eligibility or grade forecast → does not provide an individualized determination.
- Obvious private identifiers → warns against sharing them; asking how to reset a password is answered normally.
- Self-harm, assault or emergency wording → immediate 988 / 911 / Counseling / Campus Security / Title IX hand-off, never sent to the model.
- AI answers that state a date, amount, phone, email or URL not found in the retrieved sources → discarded in favour of the verified answer.
- Off-topic questions ("what is the meaning of life", "how do I pay for the subway") → never answered with an unrelated NYIT article; general questions get a labelled general-knowledge answer or an honest "I won't guess".
- "I lost my ID card" → OneCard replacement steps, not parking or tuition.

Routing accuracy is measured by `python eval/run_eval.py` on `eval/gold_questions.csv` and a separately written `eval/holdout_questions.csv`; `eval/general_questions.csv` checks the general-knowledge tier.

Keep a source-review date when policies are updated; revise the curated passages and related tests together. Measure retrieval quality with a labeled set of common paraphrases, not only carefully selected examples.

## Limitations to disclose during the BUSA 730 pitch

- The no-key mode retrieves curated explanations, handbook sections and 194 general-knowledge notes; it is not a general purpose LLM. Open-ended general questions need AI mode.
- Office guides (housing, IT, counseling, accessibility, Title IX and others) only name the office and link its page; they do not state phone numbers or hours that were not verified.
- The AI mode adds generation but is still limited to the retrieved evidence and can make errors.
- Ten intents were selected to fit the course rubric. General-knowledge questions are a labelled fallback outside those intents.
- Source links are for verification; the assistant does not have live access to university systems.
- The university is not affiliated with or responsible for this independent prototype.
