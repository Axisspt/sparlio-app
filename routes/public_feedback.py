"""
Public tester feedback — writes into admin_store without X-Admin-Token.
Does not change /api/admin/* auth contracts.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from services.admin_store import admin_store
from services.client_ip import client_ip
from services.rate_limit import public_write_limiter

router = APIRouter(prefix="/api", tags=["feedback"])


class PublicFeedbackIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    rating: Optional[int] = Field(None, ge=1, le=5)
    page: str = ""
    kind: str = "feedback"  # bug | idea | other | feedback
    honeypot: str = ""  # bots fill this; humans leave empty
    meta: Dict[str, Any] = Field(default_factory=dict)


@router.post("/feedback")
async def public_feedback(body: PublicFeedbackIn, request: Request):
    if (body.honeypot or "").strip():
        # Silent OK for bots — do not store
        return {"ok": True, "stored": False}

    allowed, retry_after = public_write_limiter.allow("feedback:" + client_ip(request))
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many feedback submissions. Please wait a moment.",
            headers={"Retry-After": str(retry_after)},
        )

    meta = dict(body.meta or {})
    meta["kind"] = (body.kind or "feedback")[:40]
    meta["ip_hash"] = str(abs(hash(client_ip(request))) % 10_000_000)
    row = admin_store.add_feedback(
        message=body.message,
        rating=body.rating,
        page=body.page,
        meta=meta,
    )
    return {"ok": True, "stored": True, "id": row.get("id"), "feedback": {"created_at": row.get("created_at")}}
