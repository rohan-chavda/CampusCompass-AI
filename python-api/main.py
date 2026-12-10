"""CampusCompass FastAPI backend: all question understanding, retrieval and AI generation.

The Next.js site is the user interface and forwards every chat message here.
The same engine is importable from Google Colab: ``from campuscompass import engine``.
"""
from __future__ import annotations

import hmac
import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from html import escape

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parent / ".env")

from campuscompass import engine, general, llm  # noqa: E402  (load .env before reading settings)
from campuscompass.corpus import CURATED, DIRECTORY, DOCS, MANUAL_CHUNKS  # noqa: E402
import logging  # noqa: E402
from contextlib import asynccontextmanager  # noqa: E402

from campuscompass.retrieval import embeddings_enabled, warm_up_embeddings  # noqa: E402

log = logging.getLogger("campuscompass")


class HistoryEntry(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)
    topicId: str | None = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[HistoryEntry] = Field(default_factory=list, max_length=8)
    style: Literal["detailed", "concise", "checklist"] = "detailed"


@asynccontextmanager
async def lifespan(_: FastAPI):
    warm_up_embeddings()
    yield


app = FastAPI(title="CampusCompass API", version="5.1.0", lifespan=lifespan)
_origins = [o.strip() for o in os.getenv("CAMPUSCOMPASS_ALLOWED_ORIGINS", "").split(",") if o.strip()]
if _origins:
    app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_methods=["POST", "GET"],
                       allow_headers=["Content-Type", "X-CampusCompass-Token"])


@app.middleware("http")
async def require_token(request: Request, call_next):
    """When CAMPUSCOMPASS_API_TOKEN is set (public hosting), only callers with the token may use /chat.

    The Next.js site sends it from its server, so strangers cannot use the AI key by calling the API directly.
    The status page and /health stay open. Unset (local and Colab use) means no check.
    """
    token = os.getenv("CAMPUSCOMPASS_API_TOKEN", "").strip()
    if token and request.url.path.rstrip("/") == "/chat":
        sent = request.headers.get("x-campuscompass-token", "")
        if not hmac.compare_digest(sent.encode(), token.encode()):
            return JSONResponse({"error": "Missing or wrong API token."}, status_code=401)
    return await call_next(request)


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


@app.get("/", response_class=HTMLResponse)
def status_page() -> str:
    """Human-readable RAG status at http://127.0.0.1:8000/ (no secrets: only whether a key is set)."""
    info = health()
    keys = {name: bool(os.getenv(var, "").strip()) for name, var in
            (("Gemini", "GEMINI_API_KEY"), ("Groq", "GROQ_API_KEY"), ("OpenAI", "OPENAI_API_KEY"))}
    ai = info["mode"] == "ai-rag"
    rows = [
        ("Status", "Running"),
        ("Answer mode", "AI + RAG (grounded answers with citations)" if ai else "Source-backed RAG (no AI key, free)"),
        ("AI provider", f"{info['provider']} · {info['model']}" if ai else "None"),
        ("API keys detected", ", ".join(f"{k}: {'yes' if v else 'no'}" for k, v in keys.items())),
        ("Last AI answer", f"{llm.STATUS['last_seconds']} s at {llm.STATUS['last_ok']}" if llm.STATUS.get("last_ok") else "None yet"),
        ("Last AI error", f"{llm.STATUS['last_error']} ({llm.STATUS['last_error_at']})" if llm.STATUS.get("last_error") else "None"),
        ("Semantic search (embeddings)", "On" if info["semanticSearch"] else "Off (keyword BM25 search)"),
        ("Curated NYIT articles", info["articles"]),
        ("Office guides", info["officeCards"]),
        ("Handbook sections (RAG chunks)", info["manualSections"]),
        ("General-knowledge notes", info["generalFacts"]),
        ("Student intents", info["intents"]),
    ]
    body = "".join(f"<tr><th>{escape(str(k))}</th><td>{escape(str(v))}</td></tr>" for k, v in rows)
    badge = "#16a34a" if ai else "#4f46e5"
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>CampusCompass API status</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>body{{font-family:system-ui,sans-serif;max-width:720px;margin:40px auto;padding:0 16px;color:#1f2937}}
h1{{margin-bottom:4px}}.badge{{display:inline-block;padding:4px 10px;border-radius:999px;color:#fff;background:{badge};font-size:14px}}
table{{border-collapse:collapse;width:100%;margin:20px 0}}th,td{{text-align:left;padding:10px;border-bottom:1px solid #e5e7eb}}
th{{width:45%;color:#6b7280;font-weight:500}}a{{color:#4f46e5}}</style></head><body>
<h1>CampusCompass API</h1><span class="badge">{'AI + RAG ready' if ai else 'Source-backed mode'}</span>
<table>{body}</table>
<p>JSON status: <a href="/health">/health</a> · Try questions: <a href="/docs">/docs</a> (POST /chat)</p>
<p style="color:#6b7280;font-size:13px">Keys are never shown here. To turn on free AI mode, put a GEMINI_API_KEY in python-api/.env and restart.</p>
</body></html>"""


@app.post("/chat")
def chat(payload: ChatRequest) -> dict:
    try:
        return engine.answer(payload.message, payload.history, payload.style)
    except Exception:  # never fail the student: log the bug, then answer without AI
        log.exception("[campuscompass] /chat failed with AI on; retrying in source-backed mode")
        result = engine.answer(payload.message, payload.history, payload.style, allow_ai=False)
        result["notice"] = "The AI service had a problem, so this is the verified knowledge-base answer."
        return result
