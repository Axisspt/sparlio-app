"""
Admin & Feedback Portal API — protected by X-Admin-Token.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Query
from pydantic import BaseModel, Field

import ai_manager
from services.admin_store import (
    admin_store,
    admin_token_configured,
    require_admin_token,
)
from services.edge_metrics import metrics

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _auth(x_admin_token: Optional[str]) -> None:
    if not admin_token_configured():
        raise HTTPException(
            status_code=503,
            detail="ADMIN_TOKEN is not set on this server.",
        )
    if not require_admin_token(x_admin_token):
        raise HTTPException(status_code=401, detail="Invalid or missing X-Admin-Token.")


class FeedbackIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    rating: Optional[int] = Field(None, ge=1, le=5)
    page: str = ""
    query: str = ""
    meta: Dict[str, Any] = Field(default_factory=dict)


class LogIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    level: str = "info"
    kind: str = "app"
    meta: Dict[str, Any] = Field(default_factory=dict)


@router.get("/status")
async def admin_status(x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token")):
    _auth(x_admin_token)
    return {
        "ok": True,
        "store": admin_store.stats(),
        "providers": ai_manager.configured_slots(),
        "ai_radar": ai_manager.radar_summary(),
        "metrics": metrics.snapshot(),
    }


@router.post("/feedback")
async def post_feedback(
    body: FeedbackIn,
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
):
    _auth(x_admin_token)
    meta = dict(body.meta or {})
    if body.query:
        meta["query"] = body.query[:1000]
    row = admin_store.add_feedback(
        message=body.message,
        rating=body.rating,
        page=body.page,
        meta=meta,
    )
    return {"ok": True, "feedback": row}


@router.get("/feedback")
async def get_feedback(
    limit: int = Query(100, ge=1, le=500),
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
):
    _auth(x_admin_token)
    return {"ok": True, "items": admin_store.list_feedback(limit)}


@router.post("/logs")
async def post_log(
    body: LogIn,
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
):
    _auth(x_admin_token)
    row = admin_store.add_log(
        message=body.message,
        level=body.level,
        kind=body.kind,
        meta=body.meta,
    )
    return {"ok": True, "log": row}


@router.get("/logs")
async def get_logs(
    limit: int = Query(100, ge=1, le=500),
    kind: str = Query(""),
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
):
    _auth(x_admin_token)
    return {"ok": True, "items": admin_store.list_logs(limit, kind=kind)}


@router.post("/backup")
async def create_backup(x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token")):
    """Snapshot admin/auth sqlite files into data/backups/ (additive ops)."""
    _auth(x_admin_token)
    from services.sqlite_backup import create_snapshots

    return create_snapshots(label="admin")


@router.get("/backups")
async def list_backups(
    limit: int = Query(20, ge=1, le=100),
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
):
    _auth(x_admin_token)
    from services.sqlite_backup import list_backups as _list

    return {"ok": True, "items": _list(limit)}


@router.get("/audit")
async def get_audit(
    limit: int = Query(100, ge=1, le=500),
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
):
    _auth(x_admin_token)
    from services.audit_log import audit_log

    return {"ok": True, "items": audit_log.list_recent(limit)}


class PersonaNoteIn(BaseModel):
    note: str = Field(..., min_length=3, max_length=500)
    audience: str = "public"  # public | creator | all
    weight: float = 1.0


@router.post("/persona/remember")
async def persona_remember(
    body: PersonaNoteIn,
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
):
    """Teach Sparlio a preference note (prompt memory — not weight training)."""
    _auth(x_admin_token)
    from services.persona_memory import persona_memory

    audience = (body.audience or "public").strip().lower()
    if audience not in ("public", "creator", "all"):
        audience = "public"
    persona_memory.remember(
        body.note,
        audience=audience,
        weight=float(body.weight or 1.0),
        meta={"source": "admin"},
    )
    return {"ok": True}


@router.get("/persona/notes")
async def persona_notes(
    limit: int = Query(50, ge=1, le=200),
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
):
    _auth(x_admin_token)
    from services.persona_memory import persona_memory

    return {"ok": True, "items": persona_memory.list_notes(limit)}
