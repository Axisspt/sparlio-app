"""
Optional SSE chat stream — additive; existing POST /api/chat unchanged.
Clients that do not use streaming keep working exactly as before.
"""
from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

import ai_manager
from services.ai_intelligence import (
    detect_hilfsdienst_redirect,
    extract_ingredients_block,
    heuristic_ingredients_from_reply,
)
from services.edge_metrics import metrics
from services.rate_limit import chat_limiter

router = APIRouter(prefix="/api", tags=["chat-stream"])


class StreamChatRequest(BaseModel):
    message: str
    history: List[Dict[str, Any]] = Field(default_factory=list)
    lang: str = "de"
    mode: str = "help"
    recipe_title: str = ""
    ingredients: List[str] = Field(default_factory=list)


def _client_key(request: Request) -> str:
    fwd = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    return fwd or (request.client.host if request.client else "anon")


@router.post("/chat/stream")
async def chat_stream(req: StreamChatRequest, request: Request):
    """
    Server-Sent Events: emits status → final JSON payload.
    Not a token stream from every provider (failover-safe); still feels instant on mobile.
    """
    msg = (req.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Bitte eine Nachricht eingeben.")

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
    history = list(req.history or [])[-12:]
    ctx: Dict[str, Any] = {}
    if req.recipe_title:
        ctx["recipe_title"] = req.recipe_title
    if req.ingredients:
        ctx["ingredients"] = list(req.ingredients)

    async def event_gen():
        yield _sse({"type": "status", "message": "thinking"})
        t0 = time.perf_counter()
        try:
            reply, engine = await ai_manager.generate_reply(
                msg, history=history, lang=lang, mode=mode, context=ctx or None
            )
            ok = engine not in ("error", "unconfigured")
        except Exception as exc:
            reply, engine, ok = f"AI error: {exc}", "error", False
        ms = (time.perf_counter() - t0) * 1000.0
        metrics.record_chat(ok=ok, engine=engine, latency_ms=ms)

        reply, redirect = detect_hilfsdienst_redirect(reply or "")
        reply, ings = extract_ingredients_block(reply)
        if mode == "recipe" and not ings:
            ings = heuristic_ingredients_from_reply(reply)

        # Gentle chunked feel without requiring provider-native streaming
        chunk_size = 48
        for i in range(0, len(reply), chunk_size):
            if await request.is_disconnected():
                return
            yield _sse({"type": "delta", "text": reply[i : i + chunk_size]})
            await asyncio.sleep(0.01)

        yield _sse(
            {
                "type": "done",
                "reply": reply,
                "engine": engine,
                "mode": mode,
                "redirect_hilfsdienst": redirect,
                "list_ingredients": ings,
                "latency_ms": round(ms, 1),
            }
        )

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
