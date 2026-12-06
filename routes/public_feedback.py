"""
Public tester feedback — stores in admin_store + Supabase, emails admin via Brevo.
"""
from __future__ import annotations

import json
import logging
import os
import time
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from services.admin_store import admin_store
from services.client_ip import client_ip
from services.rate_limit import public_write_limiter

logger = logging.getLogger("sparlio.feedback")

router = APIRouter(prefix="/api", tags=["feedback"])


class PublicFeedbackIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    rating: Optional[int] = Field(None, ge=1, le=5)
    page: str = ""
    page_url: str = ""  # typically window.location.pathname
    kind: str = "feedback"  # bug | idea | other | feedback
    user_email: str = ""
    honeypot: str = ""
    meta: Dict[str, Any] = Field(default_factory=dict)


def _admin_inbox() -> str:
    for key in (
        "SUPPORT_EMAIL",
        "FEEDBACK_EMAIL",
        "CREATOR_EMAILS",
        "SPARLIO_CREATOR_EMAILS",
        "SENDER_EMAIL",
    ):
        raw = (os.getenv(key) or "").strip()
        if not raw:
            continue
        first = raw.split(",")[0].strip()
        if first and "@" in first:
            return first
    return "noreply@sparlio.app"


def _store_supabase_row(
    *,
    message: str,
    rating: Optional[int],
    page: str,
    page_url: str,
    kind: str,
    user_email: str,
    meta: Dict[str, Any],
) -> Optional[str]:
    """Best-effort insert into Postgres (Supabase) tester_feedback table."""
    try:
        from auth_api import DATABASE_URL, get_conn, _is_pg
    except Exception:
        return None
    if not _is_pg() or not DATABASE_URL:
        return None
    row_id = "fb_" + uuid.uuid4().hex[:16]
    conn = None
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS tester_feedback (
              id TEXT PRIMARY KEY,
              created_at DOUBLE PRECISION NOT NULL,
              rating INTEGER,
              message TEXT,
              page TEXT,
              page_url TEXT,
              kind TEXT,
              user_email TEXT,
              meta_json TEXT
            )
            """
        )
        cur.execute(
            """
            INSERT INTO tester_feedback
              (id, created_at, rating, message, page, page_url, kind, user_email, meta_json)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            (
                row_id,
                time.time(),
                rating,
                (message or "")[:4000],
                (page or "")[:200],
                (page_url or "")[:800],
                (kind or "")[:40],
                (user_email or "")[:320],
                json.dumps(meta or {}, ensure_ascii=False)[:8000],
            ),
        )
        conn.commit()
        try:
            cur.close()
            conn.close()
        except Exception:
            pass
        return row_id
    except Exception as exc:
        logger.warning("supabase feedback insert failed: %s", exc)
        try:
            if conn is not None:
                conn.close()
        except Exception:
            pass
        return None


async def _notify_admin(
    *,
    message: str,
    rating: Optional[int],
    page: str,
    page_url: str,
    kind: str,
    user_email: str,
    row_id: Any,
) -> None:
    try:
        from auth_api import send_email
    except Exception:
        return
    inbox = _admin_inbox()
    stars = f"{rating}/5" if rating else "—"
    subject = f"[Sparlio Feedback] {kind or 'feedback'} · {page or 'app'} · {stars}"
    html = (
        f"<h2>Neues Tester-Feedback</h2>"
        f"<p><strong>Art:</strong> {kind}<br/>"
        f"<strong>Seite:</strong> {page}<br/>"
        f"<strong>Pfad:</strong> {page_url or '—'}<br/>"
        f"<strong>Sterne:</strong> {stars}<br/>"
        f"<strong>Nutzer:</strong> {user_email or '—'}<br/>"
        f"<strong>ID:</strong> {row_id or '—'}</p>"
        f"<pre style='white-space:pre-wrap;font-family:system-ui,sans-serif'>{message}</pre>"
    )
    text = (
        f"Feedback ({kind}) on {page}\nPath: {page_url}\nStars: {stars}\n"
        f"User: {user_email or '—'}\nID: {row_id or '—'}\n\n{message}"
    )
    try:
        await send_email(inbox, subject, html, text)
    except Exception as exc:
        logger.warning("feedback email failed: %s", exc)


@router.post("/feedback")
async def public_feedback(body: PublicFeedbackIn, request: Request):
    if (body.honeypot or "").strip():
        return {"ok": True, "stored": False}

    allowed, retry_after = public_write_limiter.allow("feedback:" + client_ip(request))
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many feedback submissions. Please wait a moment.",
            headers={"Retry-After": str(retry_after)},
        )

    page_url = (body.page_url or body.page or "")[:800]
    meta = dict(body.meta or {})
    meta["kind"] = (body.kind or "feedback")[:40]
    meta["ip_hash"] = str(abs(hash(client_ip(request))) % 10_000_000)
    meta["page_url"] = page_url
    if body.user_email:
        meta["user_email"] = (body.user_email or "").strip().lower()[:320]

    row = admin_store.add_feedback(
        message=body.message,
        rating=body.rating,
        page=body.page or page_url[:200],
        meta=meta,
    )

    pg_id = _store_supabase_row(
        message=body.message,
        rating=body.rating,
        page=body.page,
        page_url=page_url,
        kind=body.kind,
        user_email=(body.user_email or "").strip().lower(),
        meta=meta,
    )

    await _notify_admin(
        message=body.message,
        rating=body.rating,
        page=body.page,
        page_url=page_url,
        kind=body.kind,
        user_email=(body.user_email or "").strip().lower(),
        row_id=pg_id or row.get("id"),
    )

    return {
        "ok": True,
        "stored": True,
        "id": pg_id or row.get("id"),
        "feedback": {"created_at": row.get("created_at")},
    }
