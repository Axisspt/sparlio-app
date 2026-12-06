"""
Public tester feedback — writes into admin_store (+ Supabase when available),
emails creator/admin via Brevo with optional screenshot attachment.
"""
from __future__ import annotations

import base64
import logging
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from services.admin_store import admin_store
from services.client_ip import client_ip
from services.rate_limit import public_write_limiter

logger = logging.getLogger("sparlio.feedback")

router = APIRouter(prefix="/api", tags=["feedback"])

ROOT = Path(__file__).resolve().parent.parent
SHOT_DIR = ROOT / "data" / "feedback_shots"
MAX_SCREENSHOT_CHARS = 900_000  # base64 data-url / payload cap


class PublicFeedbackIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    rating: Optional[int] = Field(None, ge=1, le=5)
    page: str = ""
    page_url: str = ""
    kind: str = "feedback"  # bug | idea | other | feedback
    user_email: str = ""
    screenshot: str = ""  # data:image/...;base64,... or raw base64
    honeypot: str = ""  # bots fill this; humans leave empty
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


def _parse_screenshot(raw: str) -> tuple[Optional[bytes], str, str]:
    """Return (bytes, mime, filename_ext) or (None, '', '')."""
    data = (raw or "").strip()
    if not data or len(data) > MAX_SCREENSHOT_CHARS:
        return None, "", ""
    mime = "image/jpeg"
    ext = "jpg"
    b64 = data
    m = re.match(r"^data:(image/(?:png|jpeg|jpg|webp));base64,(.+)$", data, re.I | re.S)
    if m:
        mime = m.group(1).lower()
        if mime == "image/jpg":
            mime = "image/jpeg"
        ext = "png" if "png" in mime else "webp" if "webp" in mime else "jpg"
        b64 = m.group(2)
    try:
        blob = base64.b64decode(b64, validate=False)
    except Exception:
        return None, "", ""
    if not blob or len(blob) > 1_200_000:
        return None, "", ""
    return blob, mime, ext


def _save_screenshot(blob: bytes, ext: str) -> str:
    try:
        SHOT_DIR.mkdir(parents=True, exist_ok=True)
        name = f"{int(time.time())}_{uuid.uuid4().hex[:10]}.{ext}"
        path = SHOT_DIR / name
        path.write_bytes(blob)
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except Exception as exc:
        logger.warning("screenshot save failed: %s", exc)
        return ""


def _store_supabase_row(
    *,
    message: str,
    rating: Optional[int],
    page: str,
    page_url: str,
    kind: str,
    user_email: str,
    screenshot_path: str,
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
              screenshot_path TEXT,
              meta_json TEXT
            )
            """
        )
        import json

        cur.execute(
            """
            INSERT INTO tester_feedback
              (id, created_at, rating, message, page, page_url, kind, user_email, screenshot_path, meta_json)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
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
                (screenshot_path or "")[:400],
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
    shot_bytes: Optional[bytes],
    shot_mime: str,
    shot_ext: str,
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
        f"<strong>URL:</strong> <a href='{page_url}'>{page_url or '—'}</a><br/>"
        f"<strong>Sterne:</strong> {stars}<br/>"
        f"<strong>Nutzer:</strong> {user_email or '—'}<br/>"
        f"<strong>ID:</strong> {row_id or '—'}</p>"
        f"<pre style='white-space:pre-wrap;font-family:system-ui,sans-serif'>{message}</pre>"
        f"<p style='color:#64748b;font-size:13px'>"
        f"{'Screenshot angehängt.' if shot_bytes else 'Kein Screenshot.'}</p>"
    )
    text = (
        f"Feedback ({kind}) on {page}\nURL: {page_url}\nStars: {stars}\n"
        f"User: {user_email or '—'}\nID: {row_id or '—'}\n\n{message}"
    )
    attachments: Optional[List[Dict[str, str]]] = None
    if shot_bytes:
        attachments = [
            {
                "name": f"feedback-screenshot.{shot_ext or 'jpg'}",
                "content": base64.b64encode(shot_bytes).decode("ascii"),
                "contentType": shot_mime or "image/jpeg",
            }
        ]
    try:
        await send_email(inbox, subject, html, text, attachments=attachments)
    except Exception as exc:
        logger.warning("feedback email failed: %s", exc)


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

    shot_bytes, shot_mime, shot_ext = _parse_screenshot(body.screenshot or "")
    shot_path = _save_screenshot(shot_bytes, shot_ext) if shot_bytes else ""

    meta = dict(body.meta or {})
    meta["kind"] = (body.kind or "feedback")[:40]
    meta["ip_hash"] = str(abs(hash(client_ip(request))) % 10_000_000)
    if body.page_url:
        meta["page_url"] = (body.page_url or "")[:800]
    if body.user_email:
        meta["user_email"] = (body.user_email or "").strip().lower()[:320]
    if shot_path:
        meta["screenshot_path"] = shot_path
        meta["has_screenshot"] = True
    else:
        meta["has_screenshot"] = False

    row = admin_store.add_feedback(
        message=body.message,
        rating=body.rating,
        page=body.page or (body.page_url or "")[:200],
        meta=meta,
    )

    pg_id = _store_supabase_row(
        message=body.message,
        rating=body.rating,
        page=body.page,
        page_url=body.page_url,
        kind=body.kind,
        user_email=(body.user_email or "").strip().lower(),
        screenshot_path=shot_path,
        meta=meta,
    )

    await _notify_admin(
        message=body.message,
        rating=body.rating,
        page=body.page,
        page_url=body.page_url,
        kind=body.kind,
        user_email=(body.user_email or "").strip().lower(),
        shot_bytes=shot_bytes,
        shot_mime=shot_mime,
        shot_ext=shot_ext,
        row_id=pg_id or row.get("id"),
    )

    return {
        "ok": True,
        "stored": True,
        "id": pg_id or row.get("id"),
        "screenshot_saved": bool(shot_path),
        "feedback": {"created_at": row.get("created_at")},
    }
