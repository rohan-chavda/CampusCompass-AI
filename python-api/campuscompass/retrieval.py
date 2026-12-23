"""Hybrid retrieval: precise routing rules + BM25 over every passage + optional embeddings.

1. ``route_rule`` catches well-known student scenarios with word-boundary
   patterns (so "paid" no longer matches "aid"). It returns an article id.
2. ``search`` ranks every passage (curated articles, directory cards and the
   handbook sections) with BM25. When an OpenAI key is configured, embedding
   similarity is fused in with reciprocal-rank fusion so paraphrases such as
   "my classes got blocked" still find the right passage.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import threading
import time
from collections import Counter
from functools import lru_cache
from pathlib import Path

from .corpus import BY_ID, DOCS, PASSAGES, Passage

STOP = set("""a an and are as at be been by can could do does did for from has have how i if in is it its me my of on or our
please should so that the their them then there these they this to us was we what when where which who why will with would
you your help need want about get got just like know tell im i'm am any some into also out come mean
means best way go going still really thing things there's whats what's""".split())

# Normalise common student vocabulary onto the words used in the knowledge base.
SYNONYMS = {
    "paid": "pay", "paying": "pay", "payments": "payment", "bills": "bill", "billed": "bill", "fees": "fee",
    "classes": "class", "courses": "course", "registration": "register", "registering": "register",
    "enrolled": "enroll", "enrollment": "enroll", "enrolling": "enroll", "scholarships": "scholarship",
    "graduating": "graduation", "graduate": "graduation", "transcripts": "transcript", "advisors": "advisor",
    "adviser": "advisor", "advising": "advisor", "internships": "internship", "deadlines": "deadline",
    "dorm": "housing", "dorms": "housing", "residence": "housing", "therapist": "counseling", "therapy": "counseling",
    "counselor": "counseling", "anxious": "anxiety", "depressed": "depression", "stressed": "stress",
    "wifi": "wi-fi", "login": "password", "locked": "password", "reimburse": "refund", "refunds": "refund",
    "blocked": "hold", "block": "hold", "holds": "hold", "cost": "tuition", "price": "tuition", "money": "pay",
    "job": "career", "jobs": "career", "cv": "resume", "visa": "f-1", "dropping": "drop", "dropped": "drop",
    "withdrawing": "withdraw", "semester": "term", "semesters": "term", "exams": "exam", "finals": "exam",
}


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s@.-]", " ", str(text).lower().replace("’", "'").replace("'", ""))).strip()


def _stem(token: str) -> str:
    token = SYNONYMS.get(token, token)
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 4 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def tokenize(text: str) -> list[str]:
    return [_stem(t) for t in re.findall(r"[a-z0-9][a-z0-9-]*", normalize(text)) if t not in STOP and len(t) > 1]


class BM25:
    def __init__(self, texts: list[str], k1: float = 1.4, b: float = 0.7):
        self.docs = [Counter(tokenize(t)) for t in texts]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.lengths) / max(len(self.docs), 1)
        df = Counter(term for d in self.docs for term in d)
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
        self.k1, self.b = k1, b

    def scores(self, query: str) -> list[float]:
        terms = set(tokenize(query))
        out = []
        for doc, length in zip(self.docs, self.lengths):
            s = 0.0
            for t in terms:
                f = doc.get(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * length / self.avg))
            out.append(s)
        return out

    def coverage(self, query: str, i: int) -> float:
        """Share of the query's information (idf mass) that passage ``i`` contains."""
        terms = set(tokenize(query))
        if not terms:
            return 0.0
        known = sorted(self.idf.values())
        typical = known[len(known) // 2]
        weights = {t: self.idf.get(t, typical) for t in terms}
        return sum(w for t, w in weights.items() if t in self.docs[i]) / sum(weights.values())

    def relevance(self, query: str, i: int, raw: float) -> float:
        """0..1: share of the query's information (idf mass) this passage covers, blended with BM25 strength.

        Unknown words count as typical words, so "gym hours" does not match a passage
        just because it mentions "hours".
        """
        terms = set(tokenize(query))
        if not terms:
            return 0.0
        known = sorted(self.idf.values())
        typical = known[len(known) // 2]
        total = sum(self.idf.get(t, typical) for t in terms)
        return 0.75 * self.coverage(query, i) + 0.25 * min(raw / total, 1.0)


INDEX = BM25([p.index_text for p in PASSAGES])


# ---------------------------------------------------------------------------
# High-precision routing rules. First match wins, so specific rules come first.
# Every rule uses word boundaries; "aid" never matches inside "paid".
# ---------------------------------------------------------------------------
RULES: list[tuple[str, str]] = [
    (r"\bopt\b.*\bcpt\b|\bcpt\b.*\bopt\b", "opt_vs_cpt"),
    (r"active recall|spaced repetition|spaced practice|memori[sz]|flash ?cards?", "study_methods"),
    (r"study (plan|schedule)|time management|procrastinat", "study_plan"),
    (r"cornell notes?|note[- ]taking|take (better )?notes|lecture notes", "notes"),
    (r"credible sources?|evaluat\w* .*sources|academic research|research paper", "research"),
    (r"citation|cite sources|plagiari|paraphras|reference list|\bapa\b|\bmla\b", "citations"),
    (r"academic writing|\bessay\b|write (a|my) paper", "writing"),
    (r"\bpresentation\b|public speaking|project pitch", "presentation"),
    (r"phishing|suspicious (email|link)|fake login|scam email", "digital_safety"),
    (r"\bstudy (for|tips|better|habits|smarter)|how (do|should|can) i study|exam prep|prepare for (an |my |the )?(exam|test|midterm|final)|cramming", "study_methods"),
    # Campus directory (the review's biggest coverage gaps)
    (r"counsel(ing|or)(?! .*(aid|admission))|(friend|roommate|classmate) .*(worried|worry|acting strange|not ok|struggling)|therap(y|ist)|mental health|\banxi|\bdepress|stress(ed)?\b|overwhelm|lonely|burn(ed|t)? ?out|panic attack|grief", "counseling_wellness"),
    (r"accommodation|disabilit|accessibility|extended time|extra time on (exams?|tests?)|\badhd\b|\b504\b", "accessibility_services"),
    (r"title ix|sexual harass|harass|discriminat|stalk", "title_ix"),
    (r"\b(id card|student id|onecard|one card|campus card)\b|\b(lost|lose|replace|stolen|new|get) (my |a )?(student )?id\b", "onecard_id"),
    (r"campus security|public safety|lost and found|\bstolen\b|theft|\bstole\b|report a crime|safety escort|\blost (my |a )?(wallet|phone|keys?|laptop|bag|backpack|airpods|headphones|purse|umbrella)", "campus_security"),
    (r"immuni[sz]|vaccin|\bmmr\b|meningitis|health form", "health_immunization"),
    (r"help ?desk|password|\bpwreset\b|locked out|nyit email|email account|wi-?fi|\bduo\b|\bmfa\b|two[- ]factor|\bprint(ing|er)?\b|canvas|\bsoftware\b", "it_support"),
    (r"\bhousing\b|\bdorms?\b|residence (hall|life)|roommate|live on campus|move[- ]in", "housing"),
    (r"parking|\bpark\b|commut|shuttle", "parking_id"),
    (r"\bdining\b|meal plan|cafeteria|\bcafe\b|dining hall|(where|what) (can|do|should) i (eat|get food)|\bfood\b.*\bcampus\b|\bcampus\b.*\bfood\b|hungry|bear bytes|flex dollars", "dining"),
    (r"tutor|learning center|\blibrary\b|librarian|study (room|space|area)|place to study|where .*\bstudy\b", "tutoring_library"),
    (r"\bclubs?\b|student organi[sz]ation|student government|campusgroups|greek life|make (new )?friends|meet (new )?people|social events?|get involved", "clubs_engagement"),
    (r"how (expensive|much money) is|is (nyit|new york tech) (expensive|affordable)|per credit|tuition (rate|cost|price)|how much (is|does|will) (tuition|it cost|nyit cost)|how much does .*\bcost|cost of (a |one )?(semester|year|credit|attendance)|tuition and fees", "tuition_rates"),
    (r"(class|course|credit)\w*.*\b(another|other|a different) (college|school|university)|(another|other) (college|school|university).*\b(class|course|credit)|community college|transfer (credit|a class|a course|courses|my credits)|credits? transfer", "transfer_credit"),
    (r"change (my )?major|switch (my )?major|declare (a |my )?(major|minor)|add a minor|\bminor\b|double major", "major_minor"),
    (r"dean of students|student complaint|file a (formal )?complaint|grievance|resolve a problem|treated (me )?unfairly", "dean_of_students"),
    (r"\b(fail(ed|ing)?|flunk(ed)?) (a |my |the )?(class|course|exam|midterm|final)|failing grade|got an? f\b|probation|academic standing|dismiss|incomplete grade|\bincomplete\b|leave of absence|semester off|readmi|repeat a (class|course)|retake|pass[/ -]fail|academic integrity", "academic_policies"),
    (r"\badmission|apply to (nyit|new york tech)|prospective student|i was (admitted|accepted)|placement exam|orientation|new student checklist", "admissions"),
    # Registration and records
    (r"(class|classes|course|courses|registration|register|enroll\w*).*\b(blocked|block|won.?t let me|can.?t)\b|(blocked|can.?t|unable to) (from )?(register|enroll)", "registration_holds"),
    (r"(add[/ ]drop|withdraw\w*|drop) (deadline|last day)|last day to (add|drop|withdraw)|deadline to (add|drop|withdraw)", "academic_calendar"),
    (r"wait ?list|wait listed|(class|course|section)s? (is|are|of .* (is|are)) full|no seats|closed section|full (class|section)", "waitlist"),
    (r"pre-?req\w*|corequisit|consent required|permission required|override|permission to enroll", "prerequisite_permission"),
    (r"am i enrolled|confirm.*enroll|registered successfully|in my cart|did i register|really got in|(registration|enrollment|classes) .*went through", "enrollment_confirmation"),
    # Money: scholarship/aid vs bill. "aid" only as a whole word.
    (r"(scholarship|grant|award|\baid\b).*\b(not|isnt|hasnt|missing|pending|bill|balance)\b", "scholarship_vs_balance"),
    (r"\bpayer\b|\b(parents?|dad|mom|father|mother|guardian|family|sponsor)\b.*\b(pay|see|access|tuition|bill)", "authorized_payer"),
    (r"payment.*(not|isnt|hasnt|doesnt|isn t) ?(showing|show|posted|post|appear)|payment.*pending|payment.*\bnot\b.*(account|hub|balance)|\bpaid\b.*\b(still|yet|balance|hold)\b|already paid|payment receipt|verify.*payment", "payment_confirmation"),
    (r"\brefund|credit balance|overpayment|money back", "refunds"),
    (r"degree audit|(class|course)\w* .*\b(i have left|left to take|still need|do i still)|degree requirements|missing capstone|program requirement|missing course.*graduat", "degree_audit"),
    (r"commencement.*graduat|graduat.*commencement|degree conferral|degree conferred|walk at graduation", "graduation_vs_commencement"),
    (r"diploma|proof of degree|cediploma", "diploma_delivery"),
    (r"appeal.*\bgrade|grade appeal|incorrect grade|wrong grade|disagree.*grade|(fight|dispute|challenge|contest|unfair).*\bgrade|grade.*unfair|grade (is )?wrong", "grade_appeal"),
    (r"grade.*(not posted|hasn.?t (been )?posted|missing)|missing (final )?grade|professor.*(hasn.?t|didn.?t) post", "grades"),
    (r"enrollment verification|letter .*\benrolled|enrollment letter|(letter|proof|document) .*\b(im|i am|that i|being) .*\bstudent|verify enrollment|proof of enrollment|proof i am a student|degree verification", "enrollment_verification"),
    (r"travel signature|travel endorsement|re-?entry|international travel|travel documents", "travel_documents"),
    (r"career (office|center|services|success)|experiential education|resume review|mock interview|(find|finding|get|getting) (an |a )?internships?|internship search|(get|land|find|apply for|apply to|looking for|search for) (an |a |my )?(internship|co-?op|job)|jobs? after graduat|internships? (for|as) (an? )?(mba|grad|graduate|undergrad)", "career_services"),
    (r"\bresume\b|curriculum vitae|\bcv\b|cover letter", "resume"),
    (r"(job|internship)? ?interview|star method|behavioral questions?", "interviews"),
    (r"networking|alumni (network|mentor|event)|(connect|network|talk) with alumni|career fair|linkedin", "networking"),
    (r"which office|who.*contact|registrar vs bursar|who handles|escalat|contact (the )?(registrar|bursar|financial aid)|(registrar|bursar)\S* (office|email|phone)", "service_triage"),
    (r"\bopt\b|optional practical training", "opt"),
    (r"\bcpt\b|curricular practical training", "cpt"),
    (r"graduat.*(deadline|last day|late applic|missed|may 2027|august 2027|december 2026)|(deadline|last day|late applic|may 2027|august 2027|december 2026).*graduat|when do i apply.*graduat", "graduation_deadline"),
    (r"graduat.*(denied|rejected|pending|approved|status|unmet|missing requirement)", "graduation_status"),
    (r"\bfdc\b|financial aid disclosure|disclosure", "financial_aid_disclosure"),
    (r"financial hold|unpaid balance|past due|outstanding balance|\bhold\b.*(tuition|bill|balance|payment|financial)|(tuition|bill|balance|payment|financial).*\bhold\b", "financial_hold"),
    (r"payment plan|installment|pay monthly|monthly payment|split tuition|illumia|transact", "payment_plan"),
    (r"\bhold\b", "registration_holds"),
    (r"\bswap\b|add[/ ]drop|drop (a |the |my )?(class|course)|withdraw|change my schedule|switch (class|course)", "schedule_changes"),
    (r"\bi-?20\b|\boie\b|\bdso\b|international (student|office)|\bvisas?\b|\bf-?1\b", "international_support"),
    (r"transcript", "transcripts"),
    (r"\bgrades?\b|\bgpa\b", "grades"),
    (r"e-?bill|tuition bill|billing statement|invoice|(see|find|view|check|read|understand) (my |the )?(tuition )?bill|view.*balance|see.*balance", "billing"),
    (r"how (do|can) i pay (my |the )?(tuition|bill|balance|fees?|nyit|new york tech|for (my )?(classes|courses|tuition|school|semester|credits?))|how (do|can) i pay$|pay (my )?tuition|payment method|credit card payment|pay (by|with) (a )?credit card|echeck|flywire|transfermate|make a payment", "payments"),
    (r"financial aid|scholarship|\bfafsa\b|\bgrants?\b|\bawards?\b|\baid\b", "financial_aid"),
    (r"advis[oe]r|advising|\bengage\b", "advising"),
    (r"academic calendar|\bsemester\b|fall 20\d\d|spring 20\d\d|final exams?|start date|term start|add[/ ]drop deadline|when.*class(es)? (start|end|begin)|when (does|do) (the )?(term|semester|classes) (start|end|begin)|spring break|holiday", "academic_calendar"),
    (r"graduat|commencement", "graduation"),
    (r"\bregister|\bregistration|\benroll|get into (my )?(class|course)|schedule planner|shopping cart|sign up for .*(class|course)", "registration"),
    (r"student service hub|student portal|my tasks", "hub"),
    (r"\bbursar\b|\bregistrar\b|student services?", "contact_hub"),
]
# Official-page guides carry their own narrow patterns in ``data/nyit-guides.json`` ("routes"), so
# adding a guide does not need a code change. They are more specific than RULES and are tried first.
GUIDE_ROUTES: list[tuple[str, str]] = [(p, doc["id"]) for doc in DOCS for p in doc.get("routes", [])]
_COMPILED = [(re.compile(p), aid) for p, aid in GUIDE_ROUTES + RULES]


# A question that matches a listed one word for word always gets that guide. Guides written from official
# pages win over older articles that list the same question.
_QUESTIONS: dict[str, str] = {}
for _doc in sorted(DOCS, key=lambda d: "routes" not in d):
    for _q in _doc.get("questions", []):
        _QUESTIONS.setdefault(normalize(_q).strip(" ."), _doc["id"])


def exact_question(message: str) -> str | None:
    return _QUESTIONS.get(normalize(message).strip(" ."))


def route_rule(message: str) -> str | None:
    exact = exact_question(message)
    if exact:
        return exact
    q = normalize(message).strip(" .")
    for pattern, article_id in _COMPILED:
        if pattern.search(q) and article_id in BY_ID:
            return article_id
    return None


# ---------------------------------------------------------------------------
# Optional semantic layer (OpenAI embeddings), cached on disk.
# ---------------------------------------------------------------------------
_CACHE_DIR = Path(__file__).resolve().parents[1] / ".cache"
_EMBEDDINGS: list[list[float]] | None = None
_EMBED_FAILED = False
_WARMING = threading.Lock()


def embeddings_enabled() -> bool:
    from . import llm
    return llm.embedding_model() is not None and \
        os.getenv("CAMPUSCOMPASS_ENABLE_EMBEDDINGS", "true").lower() in ("1", "true", "yes") and not _EMBED_FAILED


def _embed(texts: list[str], timeout: float = 60.0) -> list[list[float]]:
    from . import llm
    client = llm.client(timeout=timeout)
    model = llm.embedding_model()
    out: list[list[float]] = []
    for i in range(0, len(texts), 96):
        result = client.embeddings.create(model=model, input=[t[:6000] for t in texts[i:i + 96]])
        out.extend(item.embedding for item in result.data)
    return out


def _retry_after(err: Exception) -> float | None:
    """Seconds to wait if ``err`` is a rate limit (HTTP 429), else None."""
    text = str(err)
    if getattr(err, "status_code", None) != 429 and "429" not in text and "RateLimit" not in type(err).__name__:
        return None
    m = re.search(r"retry in ([\d.]+)\s*s", text, re.I) or re.search(r"retryDelay\W+(\d+)", text)
    return min(float(m.group(1)) + 2 if m else 30.0, 90.0)


def _embed_paced(texts: list[str]) -> list[list[float]]:
    """Embed the whole corpus within free-tier limits (Gemini free: 100 embedded texts per minute).

    Sends small batches spaced out over time and waits out any 429 before retrying that batch.
    Runs in the background thread only, so chat requests never wait for it.
    """
    from . import llm
    free_tier = llm.provider() == "gemini"
    batch = int(os.getenv("CAMPUSCOMPASS_EMBED_BATCH", "30" if free_tier else "96"))
    pause = float(os.getenv("CAMPUSCOMPASS_EMBED_PAUSE", "20" if free_tier else "0"))
    out: list[list[float]] = []
    for i in range(0, len(texts), batch):
        for attempt in range(5):
            try:
                out.extend(_embed(texts[i:i + batch]))
                break
            except Exception as err:
                wait = _retry_after(err)
                if wait is None or attempt == 4:
                    raise
                print(f"[campuscompass] embedding rate limit; waiting {wait:.0f}s ({len(out)}/{len(texts)} done)")
                time.sleep(wait)
        if pause and i + batch < len(texts):
            time.sleep(pause)
    return out


def warm_up_embeddings() -> None:
    """Build the passage embeddings in a background thread so no chat request waits for it."""
    if embeddings_enabled() and _EMBEDDINGS is None:
        threading.Thread(target=_passage_embeddings, name="campuscompass-embeddings", daemon=True).start()


@lru_cache(maxsize=512)
def _query_embedding(query: str) -> tuple[float, ...]:
    return tuple(_embed([query], timeout=8.0)[0])


def _passage_embeddings() -> list[list[float]] | None:
    global _EMBEDDINGS, _EMBED_FAILED
    if _EMBEDDINGS is not None:
        return _EMBEDDINGS
    if not _WARMING.acquire(blocking=False):
        return None  # another thread is building the index; use keyword search meanwhile
    try:
        return _build_passage_embeddings()
    finally:
        _WARMING.release()


def _build_passage_embeddings() -> list[list[float]] | None:
    global _EMBEDDINGS, _EMBED_FAILED
    from . import llm
    texts = [f"{p.title}\n{p.text}" for p in PASSAGES]
    model = llm.embedding_model() or ""
    digest = hashlib.sha256((model + "\x00".join(texts)).encode()).hexdigest()[:16]
    cache = _CACHE_DIR / f"embeddings-{digest}.json"
    try:
        if cache.exists():
            _EMBEDDINGS = json.loads(cache.read_text(encoding="utf-8"))
        else:
            print(f"[campuscompass] building semantic index for {len(texts)} passages in the background...")
            _EMBEDDINGS = _embed_paced(texts)
            _CACHE_DIR.mkdir(exist_ok=True)
            cache.write_text(json.dumps(_EMBEDDINGS), encoding="utf-8")
            print(f"[campuscompass] semantic index ready ({len(_EMBEDDINGS)} passages)")
    except Exception as err:  # network, quota, bad key: keyword search still works
        print(f"[campuscompass] embeddings disabled: {type(err).__name__}: {err}")
        _EMBED_FAILED = True
        return None
    return _EMBEDDINGS


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def coverage(query: str, passage: Passage) -> float:
    return INDEX.coverage(query, PASSAGES.index(passage))


def search(query: str, k: int = 6, kinds: tuple[str, ...] | None = None) -> list[tuple[Passage, float]]:
    """Return the top passages with a 0..1 relevance score."""
    bm = INDEX.scores(query)
    candidates = [i for i, p in enumerate(PASSAGES) if kinds is None or p.kind in kinds]
    rel = {i: INDEX.relevance(query, i, bm[i]) for i in candidates}

    # Only use the semantic index once it is built; never make a chat request wait for indexing.
    vectors = _EMBEDDINGS if embeddings_enabled() else None
    if vectors:
        try:
            qv = _query_embedding(query)
            sem = {i: _cosine(qv, vectors[i]) for i in candidates}
            bm_rank = {i: r for r, i in enumerate(sorted(candidates, key=lambda i: -bm[i]))}
            sem_rank = {i: r for r, i in enumerate(sorted(candidates, key=lambda i: -sem[i]))}
            fused = {i: 1 / (60 + bm_rank[i]) + 1 / (60 + sem_rank[i]) for i in candidates}
            # Relevance for thresholds: the better of keyword and semantic evidence.
            rel = {i: max(rel[i], (sem[i] - 0.2) / 0.45) for i in candidates}
            order = sorted(candidates, key=lambda i: -fused[i])
            return [(PASSAGES[i], max(0.0, min(rel[i], 1.0))) for i in order[:k]]
        except Exception as err:
            print(f"[campuscompass] query embedding failed: {type(err).__name__}")
    order = sorted(candidates, key=lambda i: (-rel[i], -bm[i]))
    return [(PASSAGES[i], rel[i]) for i in order[:k] if bm[i] > 0]
