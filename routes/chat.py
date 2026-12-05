"""
Conversational AI routes — POST /api/chat with multi-turn history.
Modes: help (Sparlio AI Hilfsdienst) | recipe (Rezept AI)

Provider failover lives in ai_manager — this file stays thin.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import ai_manager
from config.settings import settings
from services.gemini_chat import fallback_ai_reply

logger = logging.getLogger("sparlio.routes.chat")
router = APIRouter(prefix="/api", tags=["chat"])

_ING_BLOCK_RE = re.compile(
    r"\[\[INGREDIENTS\]\]\s*([\s\S]*?)\s*\[\[/INGREDIENTS\]\]",
    re.IGNORECASE,
)


def _extract_ingredients_block(text: str) -> Tuple[str, List[str]]:
    """Strip [[INGREDIENTS]]…[[/INGREDIENTS]] and return (clean_reply, names)."""
    raw = text or ""
    found: List[str] = []
    match = _ING_BLOCK_RE.search(raw)
    if match:
        body = match.group(1) or ""
        for line in body.splitlines():
            name = line.strip().lstrip("-*•").strip()
            name = re.sub(r"^\d+[.)]\s*", "", name).strip()
            if name and name.lower() not in {x.lower() for x in found}:
                found.append(name)
        clean = (_ING_BLOCK_RE.sub("", raw)).strip()
        return clean, found
    return raw, found


class ChatTurn(BaseModel):
    role: str = "user"
    content: str = ""


class ChatRequest(BaseModel):
    message: str
    history: List[ChatTurn] = Field(default_factory=list)
    lang: str = "de"
    mode: str = "help"
    recipe_title: str = ""
    ingredients: List[str] = Field(default_factory=list)
    context: Optional[Dict[str, Any]] = None


def _safe_api_base() -> str:
    raw = (settings.public_api_base or "").strip().rstrip("/")
    if not raw:
        return ""
    low = raw.lower()
    if "localhost" in low or "127.0.0.1" in low or "0.0.0.0" in low:
        return ""
    if low.startswith("https://") or low.startswith("http://"):
        return raw
    return ""


@router.get("/chat/health")
async def chat_health():
    return {
        "ok": True,
        "status": "ok",
        "service": "sparlio-chat",
        "gemini_configured": ai_manager.gemini_configured(),
        "providers": ai_manager.configured_slots(),
        "conversational": True,
        "history_limit": settings.chat_history_limit,
        "modes": ["help", "recipe"],
    }


@router.get("/public-config")
async def public_config():
    return {
        "ok": True,
        "apiBase": _safe_api_base(),
        "chatPath": "/api/chat",
        "historyLimit": settings.chat_history_limit,
        "modes": ["help", "recipe"],
        "geminiConfigured": ai_manager.gemini_configured(),
        "providersConfigured": ai_manager.any_provider_configured(),
    }


@router.post("/chat")
async def chat(req: ChatRequest):
    """Multi-turn chat via ai_manager (Gemini → backups on 429/timeout/quota)."""
    msg = (req.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Bitte eine Nachricht eingeben.")
    if len(msg) > 4000:
        msg = msg[:4000]

    mode = (req.mode or "help").strip().lower()
    if mode not in ("help", "recipe"):
        mode = "help"

    lang = (req.lang or "de").strip().lower()[:2]
    history = list(req.history or [])
    limit = settings.chat_history_limit
    if len(history) > limit:
        history = history[-limit:]

    ctx: Dict[str, Any] = dict(req.context or {})
    if req.recipe_title:
        ctx["recipe_title"] = req.recipe_title
    if req.ingredients:
        ctx["ingredients"] = list(req.ingredients)

    try:
        reply, engine = await ai_manager.generate_reply(
            msg, history=history, lang=lang, mode=mode, context=ctx or None
        )
    except Exception as exc:
        logger.exception("Unexpected chat failure: %s", exc)
        reply, engine = fallback_ai_reply(msg, lang), "error"

    redirect = False
    if reply and "[[OPEN_HILFSDIENST]]" in reply:
        redirect = True
        reply = reply.replace("[[OPEN_HILFSDIENST]]", "").strip()

    list_ingredients: List[str] = []
    if reply and "[[INGREDIENTS]]" in reply:
        reply, list_ingredients = _extract_ingredients_block(reply)

    return {
        "ok": True,
        "reply": reply or fallback_ai_reply(msg, lang),
        "engine": engine,
        "mode": mode,
        "conversational": True,
        "gemini_configured": ai_manager.gemini_configured(),
        "providers": ai_manager.configured_slots(),
        "redirect_hilfsdienst": redirect,
        "list_ingredients": list_ingredients,
    }
