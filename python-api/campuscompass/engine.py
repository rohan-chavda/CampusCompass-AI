"""CampusCompass answer engine: the single place where questions are understood and answered.

Pipeline for every message:

1. Safety: crisis hand-off, private-data warning, course-handout boundaries.
2. Conversation: greetings, thanks, "that's confusing", "what now?", hold clarification.
3. Understanding: follow-up context + precise routing rules + hybrid search.
4. Answering:
   * With an OpenAI key: the model writes an answer grounded in the retrieved
     article, handbook sections and office cards, with [n] citations. Any date,
     amount or contact detail it states must appear in those sources or the
     curated answer is shown instead.
   * Without a key: the curated article, else the best handbook section,
     else an honest "here's who can help" answer.
"""
from __future__ import annotations

import datetime as dt
import re
from typing import Any

from . import general, llm
from .corpus import BY_ID, PASSAGE_BY_ID, Passage, sources_for
from .retrieval import coverage, exact_question, normalize, route_rule, search, tokenize
from .safety import PRIVATE_REPLY, boundary, crisis_response, private_data

INTENT_LABELS = {
    "course_registration": "Course registration", "academic_calendar": "Academic calendar",
    "tuition_payments": "Tuition & payments", "financial_aid": "Financial aid",
    "academic_advising": "Advising & student services", "graduation": "Graduation",
    "international_students": "International students", "transcripts_grades": "Transcripts & grades",
    "study_skills": "Study & research skills", "career_readiness": "Career readiness",
    "general": "General knowledge",
}
HUB = {"id": "student_service_hub", "title": "Student Service HUB", "url": "https://www.nyit.edu/students/student-service-hub/"}
OFFICES = {"id": "offices", "title": "Student Service HUB: Offices", "url": "https://www.nyit.edu/students/student-service-hub/offices/"}

ARTICLE_THRESHOLD = 0.62   # minimum relevance for a curated article / office card picked by search alone
MANUAL_THRESHOLD = 0.6    # minimum relevance for a handbook section to be quoted without AI
SUPPORT_THRESHOLD = 0.4   # minimum relevance for extra evidence given to the model
MIN_COVERAGE = 0.52      # share of the question's information a search-only article must contain
GENERAL_OVERRIDE = 0.85   # a curated general-knowledge entry this strong beats a weaker handbook match


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _get(item: Any, key: str) -> Any:
    return item.get(key) if isinstance(item, dict) else getattr(item, key, None)


def previous_topic(history: list) -> str | None:
    for item in reversed(history):
        topic = _get(item, "topicId")
        if _get(item, "role") == "assistant" and topic in BY_ID:
            return topic
    return None


def previous_user(history: list) -> str:
    for item in reversed(history):
        if _get(item, "role") == "user":
            return str(_get(item, "content") or "")[:300]
    return ""


def formatted(doc: dict, style: str) -> str:
    answer = doc["answer"].strip()
    points = [line.lstrip()[2:] for line in answer.splitlines() if line.lstrip().startswith(("- ", "* "))]
    short = doc.get("shortAnswer") or answer.splitlines()[0]
    if style == "concise":
        return short + ("\n\n**Key steps**\n" + "\n".join("- " + p for p in points[:3]) if points else "") + \
            "\n\n**Choose Full answer to see every step.**"
    if style == "checklist":
        items = "\n".join("- ☐ " + p for p in points[:8]) if points else "- ☐ Review the steps on the official page."
        return f"{short}\n\n**Action checklist**\n{items}\n\n**Before finishing:** confirm the result in the official university system."
    return answer


def reply(answer: str, *, doc: dict | None = None, intent: str | None = None, sources: list | None = None,
          follow_ups: list | None = None, mode: str = "knowledge-only", notice: str | None = None) -> dict:
    out = {
        "answer": answer,
        "intent": intent or (doc["intent"] if doc else "conversation"),
        "topicId": doc["id"] if doc else None,
        "sources": _dedupe(sources if sources is not None else (sources_for(doc) if doc else [])),
        "followUps": (follow_ups if follow_ups is not None else (doc.get("followUps", []) if doc else []))[:3],
        "mode": mode,
    }
    out["intentLabel"] = INTENT_LABELS.get(out["intent"], out["intent"])
    if notice:
        out["notice"] = notice
    return out


def _dedupe(sources: list[dict]) -> list[dict]:
    seen, out = set(), []
    for s in sources:
        url = s.get("url", "")
        if url.startswith("https://") and url not in seen:
            seen.add(url)
            out.append({k: v for k, v in s.items() if v is not None})
    return out[:6]


# ---------------------------------------------------------------------------
# Conversation layer (kept from the original Python bridge)
# ---------------------------------------------------------------------------
GREETING = re.compile(r"^(hi|hey|hello|hiya|good (morning|afternoon|evening)|yo)( there)?$")
THANKS = re.compile(r"^(thanks|thank you|thank you so much|thx|ty|got it|okay thanks|ok thanks|perfect|great thanks)$")
CONFUSED = re.compile(r"\b(confusing|confused|unclear|don'?t understand|makes no sense|not helpful|you are wrong|that'?s wrong)\b")
HOW_ARE_YOU = re.compile(r"^(how are you|how are you doing|how'?s it going|what'?s up|sup|how do you do)( today)?$")
JOKE = re.compile(r"\b(tell me a joke|say something funny|make me laugh|know any jokes?)\b")
JOKES = [
    "Why did the student bring a ladder to class? Because they heard the course was on a higher level.",
    "My GPA and my sleep schedule have one thing in common: they both need a better advisor.",
    "Why don't scientists trust atoms? Because they make up everything.",
    "I told my laptop I needed a break, and it said: \"No problem, I'll go to sleep during your presentation.\"",
]
VAGUE = {"what should i do", "what do i do", "what now", "what next", "then what", "tell me more", "explain more",
         "who do i contact", "can you explain", "what should i do now", "and then"}


def conversation(message: str, history: list, style: str) -> dict | None:
    q = re.sub(r"\s+", " ", message.lower().strip()).strip("!?., ")
    prior_id = previous_topic(history)
    previous = BY_ID.get(prior_id) if prior_id else None
    if GREETING.match(q):
        return reply("Hi! I'm CampusCompass, a student-services guide for New York Tech. Ask me about registration, holds, "
                     "tuition, financial aid, advising, graduation, international student services, transcripts, housing, "
                     "IT, wellbeing, ID cards, dining, study skills or careers, and I can answer general-knowledge questions too. "
                     "What do you need help with?",
                     intent="greeting", follow_ups=["How do I register for classes?", "I have a hold", "How do I reset my NYIT password?"])
    if HOW_ARE_YOU.match(q):
        return reply("I'm doing great, thanks for asking! Ready to help with anything from registration and financial aid "
                     "to study tips or a random general question. What's on your mind?", intent="greeting",
                     follow_ups=["How do I register for classes?", "I'm stressed about finals", "What can you help me with?"])
    if JOKE.search(q):
        joke = JOKES[len(history) // 2 % len(JOKES)]
        return reply(f"Here's one for you: {joke}\n\nNow, anything I can help you sort out today?", intent="courtesy",
                     follow_ups=["What can you help me with?", "How do I study for exams?"])
    if THANKS.match(q):
        return reply("You're welcome! Ask me anything else whenever you're ready.", intent="courtesy",
                     follow_ups=["How do I check my tuition bill?", "How do I order my transcript?"])
    if CONFUSED.search(q):
        if previous:
            return reply(f"Thanks for telling me. Let me explain **{previous['title'].lower()}** more simply.\n\n"
                         + formatted(previous, "concise") + "\n\n**Which part would you like me to explain differently?**",
                         doc=previous)
        return reply("Sorry that was confusing. What are you trying to do: clear a hold, register, pay tuition, or something else? "
                     "I'll walk you through it in simpler steps.", intent="conversation")
    if not previous and not previous_user(history) and re.search(r"\bhold\b", q) and len(q.split()) <= 6 and \
            not re.search(r"financial|advising|registration|immuniz|paid|payment|balance|tuition|bill", q):
        doc = BY_ID["registration_holds"]
        return reply("**A hold is a restriction on your account that can block registration or other services.**\n\n"
                     "Common causes are **financial holds** (account balance), **advising holds** (academic clearance) and "
                     "**missing-document or immunization holds**.\n\n"
                     "**First step:** open the Student Service HUB and check **My Tasks / Holds** to read the hold name. "
                     "You don't need to share your student ID.\n\n**Does it say financial, advising, or documentation?**",
                     doc=doc, follow_ups=["It says financial", "It's an advising hold", "It's an immunization hold"])
    if previous and prior_id in ("registration_holds", "financial_hold", "scholarship_vs_balance", "payment_confirmation"):
        if q in ("financial", "it is financial", "it says financial", "it's financial", "financial hold"):
            doc = BY_ID["financial_hold"]
            return reply(formatted(doc, style) + "\n\n**Have you already paid, enrolled in a payment plan, or not paid yet?**",
                         doc=doc, follow_ups=["I already paid", "How do payment plans work?"])
        if re.search(r"already paid|i paid|paid already|payment.*(not|still)", q):
            doc = BY_ID["payment_confirmation"]
            return reply(formatted(doc, style) + "\n\n**If the payment has posted but the hold remains, ask the Bursar to "
                         "check its release. Don't pay twice.**", doc=doc)
        if re.search(r"hold.*(still|remain|there|active)|still.*hold", q):
            doc = BY_ID["financial_hold"]
            return reply("**If the hold is still showing, confirm the reason before doing anything else.**\n\n"
                         "1. Check the hold description and payment posting in the Student Service HUB.\n"
                         "2. Check pending scholarship and Financial Aid Disclosure tasks if relevant.\n"
                         "3. Ask the Bursar whether the financial restriction has been cleared; Financial Aid can explain missing award requirements.\n\n"
                         "**Is your payment already posted, or are you waiting for a scholarship credit?**",
                         doc=doc, follow_ups=["My payment is posted", "My scholarship is pending"])
    if q in VAGUE:
        if previous:
            return reply(f"**For {previous['title'].lower()}, here's what I'd do next:**\n\n" + formatted(previous, "concise")
                         + "\n\n**Which step have you already tried?**", doc=previous)
        return reply("I can help you figure that out. **What situation are you facing?** For example a registration hold, "
                     "a missing scholarship, a graduation requirement, a housing question or exam stress.", intent="conversation",
                     follow_ups=["I have a registration hold", "How do I apply for graduation?"])
    return None


# ---------------------------------------------------------------------------
# Understanding
# ---------------------------------------------------------------------------
FOLLOW_UP = re.compile(r"^(and |what about|what if|how about|is it|does it|can i|where is it|why|when|that |it |also |"
                       r"what does|what happens|then |so |how long|who )")


def contextual_article(message: str, history: list) -> str | None:
    q = normalize(message)
    prior = previous_topic(history) or route_rule(previous_user(history))
    if not prior or prior not in BY_ID:
        return None
    group = BY_ID[prior]["intent"]
    if group == "graduation":
        if re.search(r"denied|rejected|pending|not approved|status", q): return "graduation_status"
        if re.search(r"diploma|proof of degree|certificate", q): return "diploma_delivery"
        if re.search(r"degree audit|requirement|missing course|capstone", q): return "degree_audit"
    if group == "course_registration":
        if re.search(r"full|wait.?list|no seats|closed", q): return "waitlist"
        if re.search(r"prerequisit|permission|consent", q): return "prerequisite_permission"
        if re.search(r"\bhold\b|block", q): return "registration_holds"
        if re.search(r"really got in|confirm|am i (in|enrolled)", q): return "enrollment_confirmation"
    if group in ("financial_aid", "tuition_payments") and re.search(r"\bhold\b|block", q): return "financial_hold"
    if group == "financial_aid" and re.search(r"posted|on my bill|balance|still missing", q): return "scholarship_vs_balance"
    if group == "tuition_payments" and re.search(r"confirmation|receipt|still owe|not showing", q): return "payment_confirmation"
    if FOLLOW_UP.search(q) and not route_rule(message) and len(tokenize(message)) <= 6:
        return prior
    return None


def understand(message: str, history: list) -> tuple[dict | None, str, float]:
    """Return (primary article or office card, search query, match confidence; 1.0 for a routing rule)."""
    remembered = contextual_article(message, history)
    prev = previous_user(history)
    query = f"{prev} {message}" if (remembered or (FOLLOW_UP.search(normalize(message)) and len(tokenize(message)) <= 6)) and prev else message
    article_id, score = route_rule(message) or remembered, 1.0
    if not article_id:
        hits = search(query, k=3, kinds=("article", "directory"))
        # Relevance alone can pass on one shared word ("meaning of life" -> Residence Life), so a
        # search-only pick must also cover most of the question's information.
        if hits and hits[0][1] >= ARTICLE_THRESHOLD and coverage(query, hits[0][0]) >= MIN_COVERAGE:
            article_id, score = hits[0][0].article_id, hits[0][1]
    return (BY_ID.get(article_id) if article_id else None), query, score


PRIVATE_LOOKUP = re.compile(r"\b(what('?s| is) my (gpa|balance|grade|scholarship amount|application status)|how much do i owe|"
                            r"how much (was i|am i|have i been) awarded|check my (account|balance|grades?|records?))\b")


# ---------------------------------------------------------------------------
# Answering
# ---------------------------------------------------------------------------
def related_docs(message: str, doc: dict) -> list[dict]:
    q = normalize(message)
    ids: list[str] = []
    if re.search(r"scholarship|financial aid|\baid\b", q) and re.search(r"\bhold\b|regist", q):
        ids = ["scholarship_vs_balance", "financial_aid_disclosure", "financial_hold", "registration_holds"]
    elif doc["id"] == "opt_vs_cpt":
        ids = ["opt", "cpt"]
    elif doc["id"] == "counseling_wellness" and re.search(r"lonely|alone|friends|homesick|isolated", q):
        ids = ["clubs_engagement"]
    elif doc["id"] == "payment_confirmation" and re.search(r"\bhold\b", q):
        ids = ["financial_hold"]
    return [BY_ID[i] for i in ids if i in BY_ID and i != doc["id"]]


EMPATHY = [  # (pattern on the student's words, warm opener for offline answers)
    (r"\b(lost|lose|stolen|can'?t find|missing) (my )?(id|onecard|card|wallet|phone|keys|laptop|bag)", "Oh no, that's stressful, but it's quick to sort out."),
    (r"\b(stress\w*|overwhelm\w*|anxious|anxiety|panic\w*|burn(ed|t)? ?out|can'?t cope)\b", "That sounds like a lot right now, and you're definitely not alone in feeling it."),
    (r"\b(lonely|alone|no friends|homesick|isolated)\b", "I'm sorry you're feeling that way. It's really common, especially in the first year, and it does get better."),
    (r"\b(fail(ed|ing)?|flunk\w*|bad grade|academic probation|on probation)\b", "That's a tough moment, but it's fixable and plenty of students recover from it."),
    (r"\b(confus\w*|don'?t understand|lost about|no idea)\b", "No worries, this part trips a lot of people up."),
    (r"\b(worried|scared|nervous|afraid|freaking out)\b", "I get why that's worrying. Let's figure out the next step together."),
    (r"\b(broke|can'?t afford|can'?t pay|rent is due|no money)\b", "Money stress is the worst. Let's look at what can help."),
    (r"\b(hold|blocked|won'?t let me|can'?t register)\b", "Annoying, but holds are usually straightforward to clear."),
]


def empathy(message: str) -> str:
    q = message.lower()
    return next((line + "\n\n" for pattern, line in EMPATHY if re.search(pattern, q)), "")


def local_answer(message: str, doc: dict, related: list[dict], style: str) -> str:
    text = _local_answer(message, doc, related, style)
    warm = re.match(r"\*\*(I'm (sorry|glad)|One F is hard|You're not alone|Lost your)", text)  # the guide already opens kindly
    return text if warm else empathy(message) + text


def _local_answer(message: str, doc: dict, related: list[dict], style: str) -> str:
    q = normalize(message)
    if doc["id"] in ("scholarship_vs_balance", "financial_aid_disclosure", "financial_aid") and \
            any(r["id"] == "financial_hold" for r in related):
        aid, hold = BY_ID["scholarship_vs_balance"], BY_ID["financial_hold"]
        return ("**These are probably two separate things, so check both: the missing scholarship and the hold.**\n\n"
                "**1. The scholarship**\n\n" + formatted(aid, style) +
                "\n\n**2. The hold**\n\n" + formatted(hold, style) +
                "\n\n**Privacy:** I can't see your student ledger. Don't share student IDs, account screenshots or payment credentials here.")
    if doc["id"] == "payment_confirmation" and re.search(r"\bhold\b", q):
        return formatted(doc, style) + ("\n\n**If your payment has posted but the hold is still there,** ask the Bursar to "
                                        "confirm the hold has been released. Don't pay a second time.")
    if doc["id"] == "counseling_wellness" and any(r["id"] == "clubs_engagement" for r in related):
        return formatted(doc, style) + ("\n\n**Meeting people helps too:** browse clubs and events for your campus on CampusGroups. "
                                        "Joining one or two groups you actually like is one of the easiest ways to find your people.")
    return formatted(doc, style)


def extractive_answer(passage: Passage, style: str) -> str:
    lines = [ln.strip() for ln in passage.text.splitlines() if ln.strip()]
    prose = [ln for ln in lines if not ln.startswith("-") and not ln.lower().startswith("action-oriented")]
    steps = [ln.lstrip("- ").strip() for ln in lines if ln.startswith("-")]
    title = passage.title.split(" (")[0]
    intro = f"**Here's the short version on {title.lower()}.**"
    body = " ".join(prose)[:900]
    if style == "concise":
        return f"{intro}\n\n{body[:350].rsplit(' ', 1)[0]}…"
    if style == "checklist":
        items = "\n".join("- ☐ " + s for s in steps) or "- ☐ Review the official page linked below."
        return f"{intro}\n\n**Action checklist**\n{items}"
    step_text = ("\n\n**Steps**\n" + "\n".join("- " + s for s in steps)) if steps else ""
    return f"{intro}\n\n{body}{step_text}\n\nCheck the linked university page for the current details."


FALLBACK = ("**I don't have verified NYIT information on that yet, so I won't guess.**\n\n"
            "**Where to get a reliable answer**\n"
            "- **Enrollment Services Center**, the best first stop for registration, records and billing: askesc@nyit.edu or 516.686.7878.\n"
            "- **Academic Advising**, for courses and degree plans: advising@nyit.edu.\n"
            "- **Dean of Students**, for anything else affecting student life: deanofstudents@nyit.edu or 516.686.7635.\n\n"
            "I can help with registration, holds, tuition and aid, advising, graduation, international students, transcripts, "
            "housing, IT and passwords, ID cards, dining, counseling and accessibility, campus safety, study skills and careers, "
            "plus common general-knowledge questions (AI and data, business, science, math, history, geography, college life).")
GENERAL_FALLBACK = ("**That's outside what I have verified notes on, so I won't guess.**\n\n"
                    "Right now I answer from CampusCompass's reviewed NYIT guides and its "
                    "general-knowledge notes (college life, living in New York, AI and data, business, science, math, history, "
                    "geography and writing). Open-ended general questions need AI mode, which is off right now.\n\n"
                    "Try rephrasing, or ask me about registration, tuition, financial aid, advising, graduation, ID cards, housing or careers.")


def nearest_questions(hits: list, default: list[str]) -> list[str]:
    """Turn the closest guides into tappable questions, so an unanswered question is never a dead end."""
    near = [BY_ID[p.article_id]["questions"][0] for p, score in hits
            if p.article_id and score >= 0.4 and BY_ID[p.article_id].get("questions")]
    return list(dict.fromkeys(near[:2] + default))[:3]


def link_citations(text: str, evidence: list[Passage]) -> tuple[str, list[dict]]:
    """Renumber the model's [n] markers to match the source list the student sees.

    The model numbers the passages it was given, but the page lists only the cited web pages, once each.
    Markers that point to nothing are dropped rather than shown as a dead reference.
    """
    text = llm.normalize_citations(text)
    order = [n for n in dict.fromkeys(int(m) for m in re.findall(r"\[(\d{1,2})\]", text)) if 0 < n <= len(evidence)]
    lead = [evidence[n - 1].sources[0] for n in order if evidence[n - 1].sources]
    sources = _dedupe(lead + [s for n in order for s in evidence[n - 1].sources[1:]])
    position = {s["url"]: i for i, s in enumerate(sources, 1)}

    def swap(match: re.Match) -> str:
        shown = []
        for n in map(int, re.findall(r"\d+", match.group(0))):
            first = evidence[n - 1].sources[:1] if 0 < n <= len(evidence) else []
            number = position.get(first[0]["url"]) if first else None
            if number and number not in shown:
                shown.append(number)
        return (match.group(1) if shown else "") + "".join(f"[{n}]" for n in shown)
    return re.sub(r"([ \t]*)\[\d{1,2}\](?:[ \t]*\[\d{1,2}\])*", swap, text), sources


def general_answer(message: str, history: list, style: str, hits: list, today: dt.date | None, ai: bool = True) -> dict:
    """Tiers 2 and 3: curated general knowledge, then the AI general-knowledge fallback."""
    hit = general.search_facts(message, k=1)
    fact = hit[0][0] if hit and hit[0][1] >= general.GK_THRESHOLD else None
    follow = ["What can you help me with?", "How do I register for classes?", "I lost my ID card"]
    if fact and fact.category == "about":
        out = reply(general.fact_reply_text(fact, style), intent="general", sources=[], follow_ups=follow[1:], mode="general")
        out["topicId"] = fact.id
        return out
    notice = None
    if ai:
        notes = [p for p, score in hits if score >= SUPPORT_THRESHOLD and coverage(message, p) >= 0.6][:3]
        generated = llm.compose_general(message, history, notes, style, today=today)
        if generated:
            # NYIT specifics in a general answer must still come from the notes.
            nyit_claims = " ".join(s for s in re.split(r"(?<=[.!?])\s+", generated) if re.search(r"NYIT|New York Tech", s))
            evidence = "\n".join(p.title + "\n" + p.text + "\n" + p.url for p in notes)
            if not llm.ungrounded_specifics(nyit_claims, evidence + "\n" + message):
                generated, sources = link_citations(generated, notes)
                text = generated + "\n\n*General knowledge, not NYIT-verified information.*"
                return reply(text, intent="general", sources=sources,
                             follow_ups=follow, mode="ai-general")
            notice = "The AI draft included NYIT details I couldn't verify, so it wasn't shown."
        else:
            notice = "AI generation unavailable; showing the best verified answer."
    if fact:
        out = reply(general.fact_reply_text(fact, style), intent="general", sources=[fact.source] if fact.source else [],
                    follow_ups=follow, mode="general", notice=notice)
        out["topicId"] = fact.id
        return out
    if ai and not general.looks_nyit_specific(message) and notice and "unavailable" in notice:
        return reply("Sorry, my AI helper didn't respond just now (the free tier may be busy). Give it a few seconds and ask "
                     "again. In the meantime I can answer NYIT questions like registration, tuition, financial aid or ID cards "
                     "straight from my verified guides.", intent="fallback", sources=[],
                     follow_ups=["What can you help me with?", "How do I register for classes?"])
    text = FALLBACK if general.looks_nyit_specific(message) or ai else GENERAL_FALLBACK
    return reply(text, intent="fallback", sources=[],
                 follow_ups=nearest_questions(hits, ["Which office handles my question?", "What can you help me with?"]), notice=notice)


def answer(message: str, history: list | None = None, style: str = "detailed", today: dt.date | None = None,
           allow_ai: bool = True) -> dict:
    history = list(history or [])
    message = str(message or "").strip()[:1000]
    style = style if style in ("detailed", "concise", "checklist") else "detailed"

    crisis = crisis_response(message)
    if crisis:
        return crisis
    if private_data(message):
        return reply(PRIVATE_REPLY, intent="out-of-scope", sources=[],
                     follow_ups=["How do I reset my NYIT password?", "Who can help with my account?"])
    limit = boundary(message)
    if limit:
        return reply(limit, intent="out-of-scope", sources=[],
                     follow_ups=["Which office handles my question?", "How do I find my academic advisor?"])
    chat = conversation(message, history, style)
    if chat:
        return chat

    quick = general.utility_answer(message, today)
    if quick:
        return reply(quick, intent="general", sources=[], follow_ups=["What can you help me with?"], mode="general")

    ai = allow_ai and llm.ai_enabled()
    doc, query, confidence = understand(message, history)
    hits = search(query, k=8)

    # Confidence tiers (BUSA 730 "intelligent fallback"): verified NYIT evidence first; general knowledge
    # only when NYIT retrieval is weak, or when a curated general entry clearly fits better than a
    # search-only (not rule-routed) NYIT match.
    fact = general.search_facts(message, k=1)
    fact_score = fact[0][1] if fact else 0.0
    nyit_score = confidence if doc else max((s for p, s in hits if p.kind == "manual"), default=0.0)
    # A word-for-word match on a curated general question ("how is gpa calculated") also beats a routing rule.
    clearly_general = (fact_score >= GENERAL_OVERRIDE and fact_score > nyit_score + 0.05 and (not doc or confidence < 1.0)
                       or fact_score >= general.EXACT and not exact_question(message)) and not general.looks_nyit_specific(message)
    weak_nyit = not doc and nyit_score < MANUAL_THRESHOLD and not general.looks_nyit_specific(message)
    if clearly_general or weak_nyit:
        return general_answer(message, history, style, hits, today, ai=ai)
    related = related_docs(message, doc) if doc else []

    # Evidence for the model: primary + related articles, then the best handbook sections and office cards.
    evidence: list[Passage] = [PASSAGE_BY_ID[d["id"]] for d in ([doc] if doc else []) + related]
    for passage, score in hits:
        if len(evidence) >= 6:
            break
        # Extra evidence must share most of the question's meaning; loosely related passages (exam dates for a
        # stress question) pull the model off topic.
        same_topic = any(passage.title.startswith(e.title) for e in evidence)
        if score >= SUPPORT_THRESHOLD and (same_topic or coverage(query, passage) >= 0.6) and passage.id not in {p.id for p in evidence}:
            evidence.append(passage)
    if not evidence:
        evidence = [PASSAGE_BY_ID["service_triage"], PASSAGE_BY_ID["contact_hub"]]

    private_prefix = ("**I can't see your student account or personal records,** but here's how to check it yourself.\n\n"
                      if PRIVATE_LOOKUP.search(normalize(message)) else "")

    generated = llm.compose(message, history, evidence, style, today=today) if ai else None
    if generated:
        evidence_text = "\n".join(p.title + "\n" + p.text + "\n" + p.url for p in evidence)
        missing = llm.ungrounded_specifics(generated, evidence_text + "\n" + message)
        if not missing:
            generated, sources = link_citations(generated, evidence)
            sources = sources or [s for p in evidence[:3] for s in p.sources]
            return reply(generated, doc=doc, intent=doc["intent"] if doc else "general", sources=sources,
                         follow_ups=(doc.get("followUps") if doc else ["Which office handles my question?"]), mode="ai-rag")
        print(f"[campuscompass] discarded AI answer with unsupported details: {missing[:3]}")
        notice = "The AI draft included details I couldn't verify, so this is the verified knowledge-base answer."
    else:
        notice = "AI generation unavailable; showing the verified knowledge-base answer." if ai else None

    if doc:
        text = private_prefix + local_answer(message, doc, related, style)
        sources = [s for d in [doc] + related for s in sources_for(d)]
        return reply(text, doc=doc, sources=sources, notice=notice)
    best = next(((p, s) for p, s in hits if p.kind == "manual"), None)
    if best and best[1] >= MANUAL_THRESHOLD and coverage(query, best[0]) >= MIN_COVERAGE:
        return reply(extractive_answer(best[0], style), intent="handbook", sources=best[0].sources,
                     follow_ups=["Which office handles this?", "How do I contact the Student Service HUB?"], notice=notice)
    return reply(FALLBACK, intent="fallback", sources=[],
                 follow_ups=nearest_questions(hits, ["Which office handles my question?", "How do I find my academic advisor?"]), notice=notice)
