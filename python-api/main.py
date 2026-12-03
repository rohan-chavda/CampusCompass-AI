"""CampusCompass Python API — read-only, curriculum-scoped RAG retrieval.

The serving corpus is the existing Next.js knowledge.json. This API never
requests student records, trains models, or fetches unverified websites.
"""
from __future__ import annotations

from collections import Counter
from math import log, sqrt
from pathlib import Path
import json
import re
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

DATA = Path(__file__).resolve().parent.parent / "campuscompass-nextjs" / "data" / "knowledge.json"
DOCS = json.loads(DATA.read_text(encoding="utf-8"))
BY_ID = {doc["id"]: doc for doc in DOCS}
STOP = set("a an and are as at be by can could do does for from have has how i if in is it me my of on or our please should that the their there these this to was what when where which who why will with would you your help need want about".split())


def tokenize(value: str) -> list[str]:
    return [token for token in re.findall(r"[a-z0-9]+", str(value).lower()) if token not in STOP and len(token) > 1]


def index_text(doc: dict) -> str:
    return " ".join([
        (doc["title"] + " ") * 4,
        (" ".join(doc.get("keywords", [])) + " ") * 3,
        (" ".join(doc.get("questions", [])) + " ") * 2,
        doc.get("passage", ""),
        doc.get("shortAnswer", ""),
    ])


TOKENS = [tokenize(index_text(doc)) for doc in DOCS]
FREQUENCIES = [Counter(row) for row in TOKENS]
DF = Counter(term for row in TOKENS for term in set(row))
IDF = {term: log((len(DOCS) + 1) / (count + 1)) + 1 for term, count in DF.items()}


def vector(counts: Counter) -> dict[str, float]:
    weighted = {term: (1 + log(freq)) * IDF[term] for term, freq in counts.items() if freq and term in IDF}
    length = sqrt(sum(value * value for value in weighted.values())) or 1.0
    return {term: value / length for term, value in weighted.items()}


VECTORS = [vector(freq) for freq in FREQUENCIES]


def match_id(question: str, prior: str | None = None) -> str | None:
    q = question.lower()
    if re.search(r"\b(opt|optional practical training)\b", q) and re.search(r"\bcpt\b", q):
        return "opt_vs_cpt"
    patterns = [
        (r"scholarship.*(missing|not|bill|balance)|aid.*(missing|not|bill)", "scholarship_vs_balance"),
        (r"prerequisit|corequisit|permission.*enroll|consent required", "prerequisite_permission"),
        (r"waitlist|full class|class.*full|course.*full|no seats", "waitlist"),
        (r"degree audit|missing capstone|unmet.*requirement|graduat.*missing.*course", "degree_audit"),
        (r"financial hold|hold.*(financial|paid|payment|balance)|payment.*hold", "financial_hold"),
        (r"payment.*(not post|not show|pending|receipt)|already paid|paid.*(still|yet)", "payment_confirmation"),
        (r"registration hold|hold.*registr|cannot register|unable to enroll|advising hold", "registration_holds"),
        (r"payment plan|installment|pay monthly", "payment_plan"),
        (r"refund|overpayment|credit balance", "refunds"),
        (r"who.*contact|which office|who handles", "service_triage"),
        (r"travel endorsement|travel signature|reentry|re-entry", "travel_documents"),
        (r"\bopt\b|optional practical training", "opt"),
        (r"\bcpt\b|curricular practical training", "cpt"),
        (r"transcript", "transcripts"),
        (r"graduat.*(denied|pending|rejected|status)", "graduation_status"),
        (r"graduation deadline|when.*graduat", "graduation_deadline"),
        (r"\bgradua", "graduation"),
        (r"scholarship|financial aid|\bfafsa\b", "financial_aid"),
        (r"tuition|pay.*bill|bursar", "payments"),
        (r"advisor|advising", "advising"),
        (r"register|registration|enroll.*class|enroll.*course", "registration"),
    ]
    for pattern, article_id in patterns:
        if re.search(pattern, q) and article_id in BY_ID:
            return article_id
    if prior and len(tokenize(q)) <= 4 and re.search(r"^(what if|then|still|who|which|where|why|and|how about|what about|already)", q):
        return prior if prior in BY_ID else None
    return None


def retrieve(question: str, prior: str | None = None) -> dict | None:
    preferred = match_id(question, prior)
    query_vector = vector(Counter(tokenize(question)))
    scores = [sum(weight * row.get(term, 0.0) for term, weight in query_vector.items()) for row in VECTORS]
    if preferred and preferred in BY_ID:
        return BY_ID[preferred]
    best = max(range(len(scores)), key=scores.__getitem__)
    if scores[best] < 0.085:
        return None
    return DOCS[best]


def sources_for(doc: dict) -> list[dict]:
    return [{"id": doc["id"], "title": doc["title"], "url": doc["url"]}]


def formatted(doc: dict, style: str) -> str:
    answer = doc["answer"].strip()
    if style == "detailed":
        return answer
    if style == "concise":
        points = [line for line in answer.splitlines() if line.lstrip().startswith("- ")]
        return doc.get("shortAnswer", answer.splitlines()[0]) + (
            "\n\n**Key steps**\n" + "\n".join(points[:3]) if points else ""
        )
    points = [line.lstrip()[2:] for line in answer.splitlines() if line.lstrip().startswith("- ")]
    return doc.get("shortAnswer", answer.splitlines()[0]) + "\n\n**Checklist**\n" + (
        "\n".join("- [ ] " + point for point in points[:8])
        if points else "- [ ] Review the relevant student service process."
    )


def safe_reply(text: str) -> str | None:
    lower = text.lower()
    if re.search(r"\b(ssn|social security number|sevis number|passport number|student id number|credit card number|bank account number|password is|medical record)\b", lower) or re.search(r"\b\d{3}-\d{2}-\d{4}\b", text) or re.search(r"\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b", text, re.I):
        return "Please do not share identifiers, passwords or private student records. I can explain the general process without viewing your account."
    if re.search(r"\b(predict|forecast|what are my odds|probability of)\b", lower):
        return "I can't predict individual outcomes. I can explain relevant published procedures and requirements."
    if re.search(r"\b(medical advice|diagnos|legal advice|financial advice|investment advice|should i invest)\b", lower):
        return "I can't give personalized medical, legal or financial advice. I can explain administrative procedures."
    if re.search(r"\b(am i|can i|will i|should i)\b.*\b(eligible for opt|eligible for cpt|legally work|immigration status|approved for opt)\b", lower):
        return "I can't assess personal immigration eligibility. I can explain general OPT/CPT procedures, and your designated school official can assess your case."
    return None


class HistoryEntry(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1000)
    topicId: str | None = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[HistoryEntry] = Field(default_factory=list, max_length=8)
    style: Literal["detailed", "concise", "checklist"] = "detailed"


app = FastAPI(title="CampusCompass — Python RAG API", version="1.0.0")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "engine": "python-tfidf", "documents": len(DOCS), "mode": "knowledge-only"}


@app.post("/chat")
def chat(payload: ChatRequest) -> dict:
    message = payload.message.strip()
    prior_answers = [item for item in payload.history if item.role == "assistant"]
    prior_id = prior_answers[-1].topicId if prior_answers else None
    cleaned = message.lower().strip()
    restricted = safe_reply(message)
    if restricted:
        return {"answer": restricted, "intent": "out-of-scope", "sources": [], "followUps": [], "mode": "knowledge-only"}
    if cleaned in ("hello", "hi", "hey"):
        return {"answer": "Hi! I can help with registration, tuition, holds, advising, graduation and international student procedures. What would you like to know?",
                "intent": "greeting", "sources": [], "followUps": [], "mode": "knowledge-only"}
    if re.search(r"\bhold\b", cleaned) and len(tokenize(cleaned)) <= 4 and not re.search(r"financial|advising|registration|immuniz|paid|payment|balance", cleaned):
        doc = BY_ID["registration_holds"]
        return {
            "answer": "**A university hold can block registration or other services.** Common reasons include an outstanding balance, an advising requirement, or missing documents.\n\n**First:** Check the Holds or My Tasks section in the Student Service HUB. The exact hold name identifies the responsible office.\n\n**What type of hold does it say—financial, advising, registration, or documentation?**",
            "intent": doc["intent"], "topicId": doc["id"], "sources": sources_for(doc),
            "followUps": ["It is a financial hold", "It is an advising hold"], "mode": "knowledge-only",
        }
    if prior_id in ("registration_holds", "financial_hold") and cleaned in ("financial", "financial hold", "it is financial", "it's financial"):
        doc = BY_ID["financial_hold"]
    elif prior_id in ("registration_holds", "financial_hold", "scholarship_vs_balance") and re.search(r"already paid|i paid|paid already", cleaned):
        doc = BY_ID["payment_confirmation"]
    elif prior_id in ("registration_holds", "financial_hold", "scholarship_vs_balance") and re.search(r"hold.*(still|remain|there|active)|still.*hold", cleaned):
        doc = BY_ID["financial_hold"]
    else:
        doc = retrieve(message, prior_id)

    if doc is None:
        return {"answer": "I couldn't match that to a verified CampusCompass guide yet. I can explain university procedures for registration, financial holds, scholarships, graduation, transcripts, CPT and OPT. What student process are you asking about?",
                "intent": "fallback", "sources": [], "followUps": ["I have a registration hold", "How do I register for classes?"], "mode": "knowledge-only"}

    # Compound campus scenario: a scholarship posting issue and a separate hold.
    if re.search(r"scholarship|financial aid", cleaned) and re.search(r"hold|blocked registration", cleaned):
        aid, hold = BY_ID["scholarship_vs_balance"], BY_ID["financial_hold"]
        answer = ("**These are two related but separate checks.** A missing scholarship does not prove it caused a hold.\n\n"
                  "**1. Check the scholarship or aid posting**\n" + formatted(aid, payload.style) +
                  "\n\n**2. Check the actual registration hold**\n" + formatted(hold, payload.style))
        return {"answer": answer, "intent": aid["intent"], "topicId": aid["id"],
                "sources": sources_for(aid) + sources_for(hold),
                "followUps": ["What if the hold remains?", "Who should I contact?"], "mode": "knowledge-only"}

    return {
        "answer": formatted(doc, payload.style), "intent": doc["intent"],
        "topicId": doc["id"], "sources": sources_for(doc),
        "followUps": doc.get("followUps", [])[:3], "mode": "knowledge-only",
        "notice": "Independent educational guide; verify current requirements with the university.",
    }
