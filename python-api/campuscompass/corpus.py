"""Load the CampusCompass knowledge base.

Three kinds of evidence are indexed together:

* ``article``   curated answers in ``data/knowledge.json``, ``data/student-guides.json``
                and ``data/nyit-guides.json`` (written from official NYIT pages)
* ``directory`` "where to go" office cards in ``data/campus-directory.json``
* ``manual``    sections of the seven RAG handbooks in ``rag-documents/*.txt``,
                chunked by their ``## `` headings and read at startup

Everything lives in the shared ``campuscompass-nextjs`` folder so the website,
the API and the Colab notebook all read the same files.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SHARED = Path(os.getenv("CAMPUSCOMPASS_DATA_ROOT", REPO / "campuscompass-nextjs"))
DATA = SHARED / "data"
MANUALS = SHARED / "rag-documents"
ARTICLE_FILES = ("knowledge.json", "student-guides.json", "nyit-guides.json")
DIRECTORY_FILE = "campus-directory.json"


@dataclass(frozen=True)
class Passage:
    """One retrievable unit of evidence."""
    id: str
    kind: str  # article | directory | manual
    title: str
    text: str
    url: str
    index_text: str
    article_id: str | None = None
    intent: str | None = None
    sources: list[dict] = field(default_factory=list)


def _load_json(name: str) -> list[dict]:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def load_articles() -> list[dict]:
    """Curated articles plus directory cards.

    ``student_services`` is folded into ``academic_advising`` ("advising and
    student-service navigation"), which keeps the course rubric at ten intents.
    The original value is kept as ``group`` for display.
    """
    docs: list[dict] = []
    for name in ARTICLE_FILES + (DIRECTORY_FILE,):
        for doc in _load_json(name):
            doc = dict(doc)
            doc["group"] = doc["intent"]
            doc["kind"] = "directory" if name == DIRECTORY_FILE else "article"
            if doc["intent"] == "student_services":
                doc["intent"] = "academic_advising"
            docs.append(doc)
    return docs


def sources_for(doc: dict) -> list[dict]:
    refs = doc.get("references") or []
    if refs:
        return [{"id": r.get("id", doc["id"]), "title": r.get("title", doc["title"]), "url": r["url"],
                 "updated": doc.get("updated")}
                for r in refs if str(r.get("url", "")).startswith("https://")]
    return [{"id": doc["id"], "title": doc["title"], "url": doc["url"], "updated": doc.get("updated")}]


def _article_passage(doc: dict) -> Passage:
    index = " ".join([
        (doc["title"] + " ") * 3,
        (" ".join(doc.get("keywords", [])) + " ") * 3,
        (" ".join(doc.get("questions", [])) + " ") * 2,
        doc.get("passage", ""),
        doc.get("shortAnswer", ""),
    ])
    text = doc.get("passage", "") + "\n\n" + doc.get("answer", "")
    return Passage(id=doc["id"], kind=doc["kind"], title=doc["title"], text=text.strip(), url=doc["url"],
                   index_text=index, article_id=doc["id"], intent=doc["intent"], sources=sources_for(doc))


_HEADING = re.compile(r"^## +(.+)$", re.M)
_REFERENCE = re.compile(r"^University reference:\s*(https://\S+)", re.M)


def load_manual_chunks(folder: Path = MANUALS) -> list[Passage]:
    """Split each handbook into one passage per ``## `` section."""
    passages: list[Passage] = []
    for path in sorted(folder.glob("CampusCompass_RAG_*.txt")):
        raw = path.read_text(encoding="utf-8")
        manual = raw.splitlines()[0].split("—", 1)[-1].strip() if raw else path.stem
        number = re.search(r"RAG_(\d+)", path.name)
        prefix = f"manual{number.group(1) if number else ''}"
        heads = list(_HEADING.finditer(raw))
        for i, head in enumerate(heads):
            body = raw[head.end(): heads[i + 1].start() if i + 1 < len(heads) else len(raw)]
            ref = _REFERENCE.search(body)
            url = ref.group(1) if ref else "https://www.nyit.edu/students/student-service-hub/"
            body = _REFERENCE.sub("", body)
            text = re.sub(r"\n\s*\n+", "\n", body).strip()
            title = head.group(1).strip()
            slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48]
            passages.append(Passage(
                id=f"{prefix}-{slug}", kind="manual", title=f"{title} ({manual} handbook)", text=text, url=url,
                index_text=(title + " ") * 3 + text,
                sources=[{"id": f"{prefix}-{slug}", "title": title, "url": url}],
            ))
    return passages


DOCS: list[dict] = load_articles()
BY_ID: dict[str, dict] = {doc["id"]: doc for doc in DOCS}
CURATED = [doc for doc in DOCS if doc["kind"] == "article"]
DIRECTORY = [doc for doc in DOCS if doc["kind"] == "directory"]
MANUAL_CHUNKS: list[Passage] = load_manual_chunks()
PASSAGES: list[Passage] = [_article_passage(doc) for doc in DOCS] + MANUAL_CHUNKS
PASSAGE_BY_ID = {p.id: p for p in PASSAGES}
