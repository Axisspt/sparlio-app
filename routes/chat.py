"""
Conversational AI routes — POST /api/chat with multi-turn history.
Modes: help (Sparlio AI Hilfsdienst) | recipe (Rezept AI)

Provider failover lives in ai_manager — this file stays thin.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

import ai_manager
from auth_api import optional_user
from config.settings import settings
from services.ai_intelligence import (
    detect_hilfsdienst_redirect,
    extract_ingredients_block,
)
from services.edge_metrics import metrics
from services.gemini_chat import fallback_ai_reply
from services.persona import enrich_context_for_persona, is_creator_request, resolve_assistant_lane
from services.rate_limit import chat_limiter

logger = logging.getLogger("sparlio.routes.chat")
router = APIRouter(prefix="/api", tags=["chat"])


def _client_key(request: Request) -> str:
    fwd = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    return fwd or (request.client.host if request.client else "anon")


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
async def chat(
    req: ChatRequest,
    request: Request,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
    x_sparlio_creator_token: Optional[str] = Header(None, alias="X-Sparlio-Creator-Token"),
):
    """Multi-turn chat via ai_manager (Gemini → backups on 429/timeout/quota)."""
    msg = (req.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Bitte eine Nachricht eingeben.")
    if len(msg) > 4000:
        msg = msg[:4000]

    allowed, retry_after = chat_limiter.allow("chat:" + _client_key(request))
    if not allowed:
        metrics.incr_rate_limited()
        raise HTTPException(
            status_code=429,
            detail="Too many AI requests — please wait a moment.",
            headers={"Retry-After": str(retry_after)},
        )

    mode = (req.mode or "help").strip().lower()
    if mode not in ("help", "recipe"):
        mode = "help"

    lang = (req.lang or "de").strip().lower()[:2]
    history = list(req.history or [])
    limit = settings.chat_history_limit
    if len(history) > limit:
        history = history[-limit:]

    auth_user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    creator_mode = is_creator_request(
        header_token=x_sparlio_creator_token,
        user_email=(auth_user or {}).get("email"),
    )

    ctx: Dict[str, Any] = dict(req.context or {})
    if req.recipe_title:
        ctx["recipe_title"] = req.recipe_title
    if req.ingredients:
        ctx["ingredients"] = list(req.ingredients)
    ctx = enrich_context_for_persona(ctx, creator_mode=creator_mode)
    if creator_mode:
        ctx["assistant_lane"] = resolve_assistant_lane(msg)

    t0 = time.perf_counter()
    try:
        # Instant local answers for common app/recipe asks (avoids Render timeout UX)
        from services.fast_ai import try_fast_reply

        fast = try_fast_reply(msg, mode=mode, lang=lang, context=ctx or None)
        if fast:
            reply, engine = fast
            ok = True
        else:
            reply, engine = await ai_manager.generate_reply(
                msg,
                history=history,
                lang=lang,
                mode=mode,
                context=ctx or None,
                speed_first=True,
            )
            ok = engine not in ("error", "unconfigured")
    except Exception as exc:
        logger.exception("Unexpected chat failure: %s", exc)
        reply, engine, ok = fallback_ai_reply(msg, lang), "error", False
        try:
            from services.admin_store import admin_store

            admin_store.add_log(
                message=str(exc)[:500],
                level="error",
                kind="chat",
                meta={"mode": mode, "lang": lang},
            )
        except Exception:
            pass
    metrics.record_chat(
        ok=ok, engine=engine, latency_ms=(time.perf_counter() - t0) * 1000.0
    )
    if not ok:
        try:
            from services.admin_store import admin_store

            admin_store.add_log(
                message=f"chat engine={engine}",
                level="warn",
                kind="chat",
                meta={"mode": mode, "lang": lang},
            )
        except Exception:
            pass

    reply = reply or fallback_ai_reply(msg, lang)
    reply, redirect = detect_hilfsdienst_redirect(reply)
    # Prefer explicit block; if missing in recipe mode, recover from bullet lists
    reply, list_ingredients = extract_ingredients_block(reply)
    if mode == "recipe" and not list_ingredients:
        from services.ai_intelligence import heuristic_ingredients_from_reply

        list_ingredients = heuristic_ingredients_from_reply(reply)

    return {
        "ok": True,
        "reply": reply,
        "engine": engine,
        "mode": mode,
        "persona": "sparlio",
        "creator_mode": creator_mode,
        "conversational": True,
        "gemini_configured": ai_manager.gemini_configured(),
        "providers": ai_manager.configured_slots(),
        "redirect_hilfsdienst": redirect,
        "list_ingredients": list_ingredients,
    }
