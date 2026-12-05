"""
Additive edge/ops endpoints — do not replace existing /health or /api/chat.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

import ai_manager
from services.admin_store import admin_store, admin_token_configured, require_admin_token
from services.client_ip import client_ip
from services.edge_metrics import metrics
from services.rate_limit import (
    CHAT_LIMIT,
    CHAT_WINDOW_SEC,
    client_event_limiter,
)

router = APIRouter(prefix="/api/edge", tags=["edge"])


@router.get("/capabilities")
async def edge_capabilities():
    """Discoverable high-end backend features (safe, no secrets)."""
    return {
        "status": "ok",
        "features": {
            "multi_provider_failover": True,
            "ai_free_pool": True,
            "ai_load_balance": True,
            "provider_cooldown_sec": 45,
            "shared_http_pool": True,
            "chat_rate_limit": {"limit": CHAT_LIMIT, "window_sec": CHAT_WINDOW_SEC},
            "request_id_headers": True,
            "ai_intelligence": True,
            "sse_chat_stream": True,
            "realtime_public_data_fabric": True,
            "public_feedback": True,
            "client_error_pipeline": True,
            "readiness_probe": True,
        },
        "realtime_endpoints": [
            "/api/realtime/status",
            "/api/realtime/pulse",
            "/api/realtime/shops",
            "/api/realtime/weather",
        ],
        "providers": ai_manager.configured_slots(),
    }


def _metrics_auth(x_admin_token: Optional[str]) -> None:
    """When ADMIN_TOKEN is configured, require it for metrics."""
    if not admin_token_configured():
        return
    if not require_admin_token(x_admin_token):
        raise HTTPException(status_code=401, detail="Invalid or missing X-Admin-Token.")


@router.get("/metrics")
async def edge_metrics(x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token")):
    """JSON metrics snapshot — gated when ADMIN_TOKEN is set."""
    _metrics_auth(x_admin_token)
    snap = metrics.snapshot()
    return {
        "status": "ok",
        "metrics": snap,
        "providers": ai_manager.configured_slots(),
    }


class ClientEventBatch(BaseModel):
    events: List[Dict[str, Any]] = Field(default_factory=list)
    page: str = ""
    ua: str = ""


@router.post("/client-event")
async def client_event(body: ClientEventBatch, request: Request):
    """Browser error breadcrumbs → admin_store logs (rate-limited)."""
    allowed, retry_after = client_event_limiter.allow("client:" + client_ip(request))
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many client events.",
            headers={"Retry-After": str(retry_after)},
        )
    stored = 0
    for ev in (body.events or [])[:8]:
        msg = str((ev or {}).get("message") or "").strip()
        if not msg:
            continue
        kind = str((ev or {}).get("kind") or "client")[:40]
        meta = dict((ev or {}).get("meta") or {})
        meta["page"] = (body.page or "")[:200]
        meta["ua"] = (body.ua or "")[:180]
        if (ev or {}).get("ts"):
            meta["client_ts"] = ev.get("ts")
        admin_store.add_log(message=msg[:1500], level="error", kind=kind, meta=meta)
        stored += 1
    return {"ok": True, "stored": stored}
