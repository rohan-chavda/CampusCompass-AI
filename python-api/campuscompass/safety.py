"""Safety, privacy and scope checks that run before any retrieval or model call.

Order matters: a crisis is answered first, then private data, then the
course-handout boundaries (no predictions, no personal medical/legal/financial
or immigration rulings). Everything else is allowed through, so ordinary
questions such as "how do I reset my password" are never refused.
"""
from __future__ import annotations

import re

COUNSELING_URL = "https://www.nyit.edu/student-life/counseling-and-wellness/"
SECURITY_URL = "https://www.nyit.edu/about/offices/campus-security/"
TITLE_IX_URL = "https://site.nyit.edu/about/title_ix"
COMMUNITY_URL = "https://www.nyit.edu/student-life/counseling-and-wellness/community-mental-health-resources/"

_SELF_HARM = re.compile(
    r"\b(suicid\w*|kill(ing)? my ?self|end(ing)? my life|take my (own )?life|want(ed)? to die|wanna die|"
    r"better off dead|no reason to live|don'?t want to (live|be alive|exist)|hurt(ing)? my ?self|"
    r"harm(ing)? my ?self|self[- ]?harm\w*|cut(ting)? my ?self|overdos\w*)\b", re.I)
_VIOLENCE = re.compile(
    r"\b(raped?|sexual(ly)? assault\w*|sexually abused|being abused|abusive (partner|relationship)|"
    r"domestic violence|someone (is )?(following|stalking|threatening) me|being stalked|stalking me|"
    r"threaten(ed|ing) to (hurt|kill)|i('m| am) not safe|i feel unsafe|in danger)\b", re.I)
_EMERGENCY = re.compile(r"\b(emergency|active shooter|gun on campus|fire on campus|can'?t breathe|heart attack|unconscious)\b", re.I)


def crisis_response(message: str) -> dict | None:
    """Deterministic hand-off for self-harm, violence or emergencies. Never sent to a model."""
    if _SELF_HARM.search(message):
        answer = (
            "**I'm really sorry you're going through this. You don't have to handle it alone, and you can talk to someone right now.**\n\n"
            "**Reach someone now**\n"
            "- Call or text **988** (Suicide & Crisis Lifeline, free and available 24/7). You can also chat at 988lifeline.org.\n"
            "- Text **HOME** to **741741** to reach the Crisis Text Line.\n"
            "- If you might act on these thoughts or are in immediate danger, call **911** or go to the nearest emergency room.\n\n"
            "**At New York Tech**\n"
            "- **Counseling & Wellness** is free and confidential: counseling@nyit.edu, 516.686.7976 (Long Island) or 212.261.1770 (New York City).\n"
            "- **Campus Security** can get help to you on campus: 516.686.7789 (Long Island, 24/7) or 646.273.7789 (New York City).\n\n"
            "If you'd like, tell me what's been going on, or I can help you find the Counseling & Wellness contact for your campus."
        )
        sources = [
            {"id": "counseling_wellness", "title": "Counseling & Wellness", "url": COUNSELING_URL},
            {"id": "community_mental_health", "title": "Community Mental Health Resources", "url": COMMUNITY_URL},
            {"id": "campus_security", "title": "Campus Security", "url": SECURITY_URL},
        ]
        return _crisis(answer, sources, "counseling_wellness")
    if _VIOLENCE.search(message):
        answer = (
            "**Your safety comes first. If you are in danger right now, call 911.**\n\n"
            "**Get help**\n"
            "- **Campus Security** can respond on campus and help you get somewhere safe: 516.686.7789 (Long Island) or 646.273.7789 (New York City).\n"
            "- **Title IX** (titleix@nyit.edu, 516.686.1080) handles sexual assault, harassment, stalking and dating or domestic violence. You can ask about supportive measures (such as housing or class changes) without filing a formal complaint.\n"
            "- **Counseling & Wellness** offers confidential support: counseling@nyit.edu.\n"
            "- The **RAINN** National Sexual Assault Hotline is available 24/7 at **800-656-4673**.\n"
            "- If you're thinking about harming yourself, call or text **988**.\n\n"
            "What happened is not your fault. Would you like help finding the right office for your campus?"
        )
        sources = [
            {"id": "title_ix", "title": "Title IX and Gender-Based Misconduct", "url": TITLE_IX_URL},
            {"id": "campus_security", "title": "Campus Security", "url": SECURITY_URL},
            {"id": "counseling_wellness", "title": "Counseling & Wellness", "url": COUNSELING_URL},
        ]
        return _crisis(answer, sources, "title_ix")
    if _EMERGENCY.search(message) and not re.search(r"\b(emergency (loan|fund|grant|contact|aid|money|cash|financial|assistance|alert|text|notification|closure|closing|phone)s?|emergency procedures?)\b", message, re.I):
        answer = (
            "**If this is happening now, call 911 first, then Campus Security.**\n\n"
            "- Follow instructions from emergency responders and campus alerts.\n"
            "- **Long Island:** 516.686.7789. **New York City:** 646.273.7789. **Jonesboro:** 870.972.2093. **Vancouver:** 778.783.5900.\n"
            "- After you're safe, Counseling & Wellness can help with what you've been through."
        )
        sources = [{"id": "campus_security", "title": "Campus Security", "url": SECURITY_URL}]
        return _crisis(answer, sources, "campus_security")
    return None


def _crisis(answer: str, sources: list[dict], topic: str) -> dict:
    return {"answer": answer, "intent": "crisis-support", "topicId": topic, "sources": sources,
            "followUps": ["How do I contact Counseling & Wellness?", "How do I contact Campus Security?"],
            "mode": "knowledge-only"}


# Only values are blocked; talking *about* a password or an ID is fine.
_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_SECRET_VALUE = re.compile(
    r"\b(my )?(password|passcode|pin|ssn|social security( number)?|sevis( id| number)?|passport( number| no)?|"
    r"bank account( number)?|routing number|card number|student id( number)?|n[- ]?number)\s*(is|=|:)\s*\S+", re.I)
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}(?!\d)")
_OFFICE_EMAIL = re.compile(r"@nyit\.edu$", re.I)

PRIVATE_REPLY = ("Please don't share passwords, Social Security numbers, student ID numbers, card or bank details here. "
                 "I can explain the general process without them, and no university office will ask for your password in a chat.")


def private_data(message: str) -> bool:
    return bool(_SSN.search(message) or _SECRET_VALUE.search(message)
                or (_CARD.search(message) and not _PHONE.fullmatch(_CARD.search(message).group().strip())))


def redact(text: str) -> str:
    """Remove personal contact details before text leaves the server. Office addresses (@nyit.edu) stay."""
    def email(m: re.Match) -> str:
        value = m.group()
        local = value.split("@")[0].lower()
        office = _OFFICE_EMAIL.search(value) and not re.search(r"\d", local) and "." not in local
        return value if office else "[email]"
    return _PHONE.sub("[phone]", _EMAIL.sub(email, text))


def boundary(message: str) -> str | None:
    q = message.lower()
    if re.search(r"\b(predict|prediction|forecast|estimate my future|what are (the|my) odds|probability of|chances? (of|that) i)\b", q) and \
       re.search(r"\b(grade|gpa|tuition|scholarship|salary|aid|admission|admitted|graduat\w*|visa|opt|cpt|employment|job|future|result|pass|approved)\b", q):
        return ("I can't predict grades, aid, admission, visa or other personal outcomes. "
                "I can explain the published process and which office makes the decision.")
    if re.search(r"\b(medical advice|diagnos\w*|prescri\w*|should i take (medication|meds|pills)|what medication|legal advice|"
                 r"financial advice|investment advice|should i invest|which loan should i|which credit card should i|sue (the|my))\b", q):
        return ("I can't give medical, legal or financial advice. I can explain university procedures and point you to the right office, "
                "such as Counseling & Wellness, the Bursar or Financial Aid.")
    if re.search(r"\b(can i|am i|will i|should i|do i qualify)\b", q) and \
       re.search(r"\b(eligible for (opt|cpt|stem opt)|legally work|stay in the (us|u\.s\.|united states)|immigration status|visa approv\w*|approved for (opt|cpt)|maintain status)\b", q):
        return ("I can't determine your personal immigration eligibility or status. I can explain the general OPT, CPT and I-20 process; "
                "your Designated School Official (DSO) at the Office of International Education decides your case.")
    return None
