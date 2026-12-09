"""CampusCompass FastAPI backend: all question understanding, retrieval and AI generation.

The Next.js site is the user interface and forwards every chat message here.
The same engine is importable from Google Colab: ``from campuscompass import engine``.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parent / ".env")

from campuscompass import engine, general, llm  # noqa: E402  (load .env before reading settings)
from campuscompass.corpus import CURATED, DIRECTORY, DOCS, MANUAL_CHUNKS  # noqa: E402
from campuscompass.retrieval import embeddings_enabled  # noqa: E402


class HistoryEntry(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)
    topicId: str | None = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[HistoryEntry] = Field(default_factory=list, max_length=8)
    style: Literal["detailed", "concise", "checklist"] = "detailed"


app = FastAPI(title="CampusCompass API", version="5.0.0")
_origins = [o.strip() for o in os.getenv("CAMPUSCOMPASS_ALLOWED_ORIGINS", "").split(",") if o.strip()]
if _origins:
    app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_methods=["POST", "GET"], allow_headers=["Content-Type"])


@app.get("/health")
def health() -> dict:
    return {
        "ok": True,
        "engine": "python-hybrid-rag",
        "mode": "ai-rag" if llm.ai_enabled() else "knowledge-only",
        "provider": llm.provider() if llm.ai_enabled() else None,
        "model": llm.model_name() if llm.ai_enabled() else None,
        "semanticSearch": embeddings_enabled(),
        "articles": len(CURATED),
        "officeCards": len(DIRECTORY),
        "manualSections": len(MANUAL_CHUNKS),
        "documents": len(DOCS),
        "intents": len({d["intent"] for d in DOCS}),
        "generalFacts": len(general.FACTS),
    }


@app.post("/chat")
def chat(payload: ChatRequest) -> dict:
    return engine.answer(payload.message, payload.history, payload.style)
