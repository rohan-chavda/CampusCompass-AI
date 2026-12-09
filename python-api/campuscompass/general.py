"""General-knowledge layer: what CampusCompass does when a question is not about NYIT services.

The course's "intelligent fallback" design has three confidence tiers:

1. High confidence (NYIT evidence found): grounded answer from the NYIT guides (engine.py).
2. Medium confidence: the curated general-knowledge dataset in
   ``data/general-knowledge.json`` (college life, living in New York, AI/ML/NLP,
   business, science, math, history, geography, writing). Offline, no API key.
3. Low confidence: with an OpenAI key, a clearly labelled general-knowledge
   answer from the model (llm.compose_general). Without a key, built-in
   utilities (arithmetic, percentages, unit conversion, today's date) and then an
   honest fallback.

No live web lookups: the course's rules exclude unverified online content as a knowledge source.
"""
from __future__ import annotations

import ast
import datetime as dt
import json
import operator
import re
from dataclasses import dataclass

from .corpus import DATA
from .retrieval import BM25, normalize, tokenize

GK_FILE = DATA / "general-knowledge.json"
GK_THRESHOLD = 0.72  # minimum relevance for a curated general-knowledge entry
EXACT = 1.01        # score for a question that matches a stored phrasing word for word

CATEGORY_LABELS = {
    "about": "About CampusCompass", "college_life": "College life", "living_in_new_york": "Living in New York",
    "ai_and_data": "AI & data", "business": "Business", "science": "Science", "math": "Math",
    "history_and_civics": "History & civics", "geography": "Geography", "language_and_writing": "Writing",
    "everyday": "Everyday", "utility": "Quick answer",
}


@dataclass(frozen=True)
class Fact:
    id: str
    category: str
    title: str
    answer: str
    questions: tuple[str, ...]
    source: dict | None


_ROWS: list[dict] = json.loads(GK_FILE.read_text(encoding="utf-8")) if GK_FILE.exists() else []
FACTS: list[Fact] = [Fact(r["id"], r["category"], r["title"], r["answer"], tuple(r.get("questions", [])), r.get("source"))
                     for r in _ROWS]
# Index titles, phrasings and keywords (not the answer text, which would let long answers match anything).
INDEX = BM25([" ".join([(r["title"] + " ") * 2, " ".join(r.get("questions", [])), " ".join(r.get("keywords", [])) * 2])
              for r in _ROWS])


_FILLER = re.compile(r"\b(explain|define|definition of|meaning of|describe|tell me|can you|could you|please|briefly|"
                     r"in simple terms|simply|quick question|i want to know|do you know)\b")
_EXACT = {normalize(q).strip(" ?"): i for i, r in enumerate(_ROWS) for q in r.get("questions", [])}


def search_facts(query: str, k: int = 3) -> list[tuple[Fact, float]]:
    """Curated facts ranked by 0..1 relevance. An exact match on a stored phrasing scores 1.0."""
    q = normalize(query).strip(" ?")
    exact = _EXACT.get(q)
    if exact is not None:
        return [(FACTS[exact], EXACT)]
    query = _FILLER.sub(" ", q)
    if not FACTS or not tokenize(query):
        return []
    raw = INDEX.scores(query)
    scored = [(i, INDEX.relevance(query, i, raw[i])) for i in range(len(FACTS)) if raw[i] > 0]
    scored.sort(key=lambda x: (-x[1], -raw[x[0]]))
    return [(FACTS[i], s) for i, s in scored[:k]]


def best_fact(query: str) -> tuple[Fact, float] | None:
    hits = search_facts(query, k=1)
    return hits[0] if hits and hits[0][1] >= GK_THRESHOLD else None


# ---------------------------------------------------------------------------
# Utilities: arithmetic, percentages, unit conversion, date and time
# ---------------------------------------------------------------------------
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv,
        ast.USub: operator.neg, ast.UAdd: operator.pos}


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("exponent too large")
        return _OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("unsupported expression")


def _fmt(x: float) -> str:
    if abs(x - round(x)) < 1e-9 and abs(x) < 1e15:
        return f"{int(round(x)):,}"
    return f"{x:,.4f}".rstrip("0").rstrip(".")


_PERCENT_OF = re.compile(r"(?:what is |whats |calculate )?(\d+(?:\.\d+)?)\s*(?:%|percent) of \$?(\d[\d,]*(?:\.\d+)?)")
_EXPR = re.compile(r"^(?:what is|whats|what's|calculate|compute|solve|how much is)?\s*([-+*/().%^\d\sx×÷]+?)\s*(?:=|\?)?\s*$")

_UNITS = {  # unit -> (dimension, factor to base unit)
    "km": ("length", 1000.0), "kilometer": ("length", 1000.0), "kilometre": ("length", 1000.0),
    "m": ("length", 1.0), "meter": ("length", 1.0), "metre": ("length", 1.0),
    "cm": ("length", 0.01), "centimeter": ("length", 0.01), "mm": ("length", 0.001),
    "mile": ("length", 1609.344), "mi": ("length", 1609.344), "yard": ("length", 0.9144),
    "foot": ("length", 0.3048), "feet": ("length", 0.3048), "ft": ("length", 0.3048),
    "inch": ("length", 0.0254), "inche": ("length", 0.0254), "in": ("length", 0.0254),
    "kg": ("mass", 1.0), "kilogram": ("mass", 1.0), "g": ("mass", 0.001), "gram": ("mass", 0.001),
    "lb": ("mass", 0.45359237), "pound": ("mass", 0.45359237), "oz": ("mass", 0.028349523), "ounce": ("mass", 0.028349523),
    "l": ("volume", 1.0), "liter": ("volume", 1.0), "litre": ("volume", 1.0), "ml": ("volume", 0.001),
    "gallon": ("volume", 3.785411784), "gal": ("volume", 3.785411784),
}
_CONVERT = re.compile(r"(?:convert |how many \w+ (?:is|are|in) )?(-?\d+(?:\.\d+)?)\s*(°|degrees? )?([a-z]+)\.? (?:to|in|into) (°|degrees? )?([a-z]+)")
_TEMP = {"c": "C", "celsius": "C", "f": "F", "fahrenheit": "F"}


def _unit(word: str) -> str:
    word = word.lower()
    return word[:-1] if word not in _UNITS and word.endswith("s") else word


def utility_answer(message: str, today: dt.date | None = None) -> str | None:
    q = message.lower().replace(",", "").replace("’", "'").strip().rstrip("?.! ")
    today = today or dt.date.today()

    if re.fullmatch(r"(what('?s| is) )?(today'?s date|the date( today)?|today)|what day is (it|today)|what('?s| is) the day today", q):
        return f"Today is **{today:%A, %B} {today.day}, {today.year}**."
    if re.fullmatch(r"what year is (it|this)", q):
        return f"It's **{today.year}**."

    m = _PERCENT_OF.search(q)
    if m:
        pct, base = float(m.group(1)), float(m.group(2).replace(",", ""))
        return f"**{_fmt(pct)}% of {_fmt(base)} is {_fmt(pct / 100 * base)}.**"

    m = _CONVERT.search(q)
    if m:
        value, a, b = float(m.group(1)), m.group(3), m.group(5)
        if a in _TEMP and b in _TEMP and _TEMP[a] != _TEMP[b]:
            out = value * 9 / 5 + 32 if _TEMP[a] == "C" else (value - 32) * 5 / 9
            return f"**{_fmt(value)} °{_TEMP[a]} = {_fmt(round(out, 2))} °{_TEMP[b]}.**"
        ua, ub = _unit(a), _unit(b)
        if ua in _UNITS and ub in _UNITS and _UNITS[ua][0] == _UNITS[ub][0]:
            out = value * _UNITS[ua][1] / _UNITS[ub][1]
            return f"**{_fmt(value)} {a} = {_fmt(round(out, 4))} {b}.**"

    m = _EXPR.match(q)
    if m and re.search(r"\d\s*[-+*/x×÷^%]\s*[\d(]", m.group(1)):
        expr = m.group(1).replace("×", "*").replace("÷", "/").replace("^", "**")
        expr = re.sub(r"(?<=\d)\s*x\s*(?=[\d(])", "*", expr)
        try:
            value = _eval(ast.parse(expr, mode="eval"))
        except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
            return None
        return f"**{m.group(1).strip()} = {_fmt(value)}**"
    return None


# ---------------------------------------------------------------------------
# Is this a general (non-NYIT) question?
# ---------------------------------------------------------------------------
_NYIT = re.compile(r"\b(nyit|new york tech|old westbury|registrar|bursar|tuition|financial aid|fafsa|scholarship|student service hub|"
                   r"\bhub\b|canvas|transcript|i-?20|\bopt\b|\bcpt\b|my account|\bholds?\b|enroll\w*|regist\w*|onecard|commencement)\b")


def looks_nyit_specific(message: str) -> bool:
    return bool(_NYIT.search(normalize(message)))


def fact_reply_text(fact: Fact, style: str) -> str:
    label = CATEGORY_LABELS.get(fact.category, "General knowledge")
    if fact.category == "about":
        return fact.answer
    body = fact.answer
    if style == "concise":
        body = re.split(r"(?<=[.!?])\s+", body, maxsplit=2)
        body = " ".join(body[:2])
    return f"{body}\n\n*General knowledge · {label}. This isn't NYIT-specific information.*"
