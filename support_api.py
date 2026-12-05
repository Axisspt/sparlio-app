"""
Sparlio Help & Kontakt backend:
- Contact tickets via Brevo
- Multilingual AI support chat
- App star ratings + exit survey
- GDPR account deletion (user-scoped wipe)
"""
from __future__ import annotations

import json
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

import env_bootstrap  # noqa: F401
from auth_api import (
    DATABASE_URL,
    get_conn,
    optional_user,
    require_user,
    send_email,
)
import ai_manager
from services.chat_guard import enforce_chat_rate_limit
from services.client_ip import client_ip
from services.rate_limit import public_write_limiter
from sparlio_chat_core import (
    SPARLIO_SUPPORT_KNOWLEDGE,  # noqa: F401 — re-export for any external imports
    fallback_ai_reply as _fallback_ai_reply,
    normalize_history as _normalize_history,
)

logger = logging.getLogger("sparlio.support")
router = APIRouter(prefix="/api/support", tags=["support"])

SUPPORT_INBOX = (os.getenv("SUPPORT_EMAIL") or os.getenv("SENDER_EMAIL") or "noreply@sparlio.app").strip()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_pg() -> bool:
    return (DATABASE_URL or "").startswith("postgres")


def _db_exec(query: str, params: tuple = (), fetch: str = "none"):
    is_pg = _is_pg()
    q = query.replace("?", "%s") if is_pg else query
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(q, params)
        res = None
        if fetch == "one":
            row = cur.fetchone()
            if row is not None:
                cols = [d[0] for d in cur.description]
                res = row if isinstance(row, dict) else dict(zip(cols, row))
        elif fetch == "all":
            rows = cur.fetchall()
            cols = [d[0] for d in cur.description] if cur.description else []
            res = []
            for row in rows:
                res.append(row if isinstance(row, dict) else dict(zip(cols, row)))
        conn.commit()
        cur.close()
        return res
    finally:
        conn.close()


def ensure_support_tables() -> None:
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS app_feedback (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL DEFAULT '',
                stars INTEGER NOT NULL DEFAULT 0,
                comment TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT 'rating',
                created_at TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS support_tickets (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL DEFAULT '',
                message TEXT NOT NULL DEFAULT '',
                user_id TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS exit_surveys (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL DEFAULT '',
                reason TEXT NOT NULL DEFAULT '',
                improve TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
        cur.close()
    finally:
        conn.close()


try:
    ensure_support_tables()
except Exception:
    pass


class ContactReq(BaseModel):
    name: str = ""
    email: str
    category: str = "Allgemein"
    message: str


class ChatMessage(BaseModel):
    role: str = "user"
    content: str


class AiChatReq(BaseModel):
    message: str
    history: List[ChatMessage] = Field(default_factory=list)
    lang: str = "de"


class RatingReq(BaseModel):
    stars: int
    comment: str = ""


class ExitSurveyReq(BaseModel):
    reason: str = ""
    improve: str = ""


class DeleteAccountReq(BaseModel):
    confirm_text: str = ""
    confirmed: bool = False



def _enforce_public_write(request: Request, bucket: str) -> None:
    allowed, retry_after = public_write_limiter.allow(f"{bucket}:" + client_ip(request))
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please wait a moment.",
            headers={"Retry-After": str(retry_after)},
        )


@router.post("/contact")
async def support_contact(
    req: ContactReq,
    request: Request,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    _enforce_public_write(request, "support-contact")
    ensure_support_tables()
    email = (req.email or "").strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(400, "Ungültige E-Mail-Adresse.")
    message = (req.message or "").strip()
    if len(message) < 5:
        raise HTTPException(400, "Bitte eine Nachricht eingeben.")
    name = (req.name or "").strip() or email.split("@")[0]
    category = (req.category or "Allgemein").strip()[:80]
    user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    user_id = (user or {}).get("user_id") or ""

    ticket_id = "T-" + uuid.uuid4().hex[:10].upper()
    _db_exec(
        """
        INSERT INTO support_tickets (id, name, email, category, message, user_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (ticket_id, name, email, category, message, user_id, _utc_now()),
    )
    # Funnel into admin/creator inquiry feed (email kept in meta for creator reply)
    try:
        from services.admin_store import admin_store

        admin_store.add_feedback(
            message=message,
            rating=None,
            page="help_contact",
            meta={
                "kind": "contact",
                "ticket_id": ticket_id,
                "email": email,
                "name": name,
                "category": category,
                "user_id": user_id,
            },
        )
    except Exception:
        pass

    staff_html = (
        f"<h2>Neues sparlio. Support-Ticket {ticket_id}</h2>"
        f"<p><strong>Name:</strong> {name}<br/>"
        f"<strong>E-Mail:</strong> {email}<br/>"
        f"<strong>Kategorie:</strong> {category}<br/>"
        f"<strong>user_id:</strong> {user_id or '—'}</p>"
        f"<pre style='white-space:pre-wrap'>{message}</pre>"
    )
    await send_email(
        SUPPORT_INBOX,
        f"[sparlio. Support] {category} · {ticket_id}",
        staff_html,
        f"Ticket {ticket_id}\nFrom: {name} <{email}>\nCategory: {category}\n\n{message}",
    )
    await send_email(
        email,
        f"sparlio. — wir haben deine Nachricht erhalten ({ticket_id})",
        (
            f"<div style='font-family:system-ui,sans-serif;color:#163020'>"
            f"<h2>Danke, {name}!</h2>"
            f"<p>Wir haben dein Anliegen <strong>{category}</strong> erhalten "
            f"(Ticket <strong>{ticket_id}</strong>) und melden uns so bald wie möglich.</p>"
            f"<p style='font-size:13px;color:#64748b'>Deine Nachricht:<br/>{message}</p>"
            f"</div>"
        ),
        f"Hallo {name}, wir haben dein Anliegen ({category}) als Ticket {ticket_id} erhalten.",
    )
    return {"ok": True, "ticket_id": ticket_id}


@router.post("/ai-chat")
async def support_ai_chat(req: AiChatReq, request: Request):
    """Legacy Hilfsdienst path — prefer POST /api/chat. Same limiter as chat."""
    enforce_chat_rate_limit(request, bucket="chat")
    msg = (req.message or "").strip()
    if not msg:
        raise HTTPException(400, "Bitte eine Nachricht eingeben.")
    if len(msg) > 4000:
        msg = msg[:4000]
    lang = (getattr(req, "lang", None) or "de").strip().lower()[:2]
    history = list(req.history or [])
    if len(history) > 24:
        history = history[-24:]
    try:
        reply, engine = await ai_manager.generate_reply(
            msg, history=history, lang=lang, mode="help"
        )
    except Exception as exc:
        logger.warning("AI support failed, using fallback: %s", exc)
        reply, engine = _fallback_ai_reply(msg, lang), "error"
    return {
        "ok": True,
        "reply": reply or _fallback_ai_reply(msg, lang),
        "engine": engine,
        "conversational": True,
    }


@router.post("/rating")
async def support_rating(
    req: RatingReq,
    request: Request,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    _enforce_public_write(request, "support-rating")
    ensure_support_tables()
    stars = int(req.stars or 0)
    if stars < 1 or stars > 5:
        raise HTTPException(400, "Bitte 1–5 Sterne wählen.")
    user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    fid = "fb_" + uuid.uuid4().hex[:12]
    _db_exec(
        """
        INSERT INTO app_feedback (id, user_id, stars, comment, source, created_at)
        VALUES (?, ?, ?, ?, 'rating', ?)
        """,
        (fid, (user or {}).get("user_id") or "", stars, (req.comment or "").strip()[:2000], _utc_now()),
    )
    return {"ok": True, "id": fid}


@router.post("/exit-survey")
async def support_exit_survey(
    req: ExitSurveyReq,
    request: Request,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    _enforce_public_write(request, "support-exit")
    ensure_support_tables()
    user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    sid = "ex_" + uuid.uuid4().hex[:12]
    # Store without requiring login — user_id empty if anonymous
    _db_exec(
        """
        INSERT INTO exit_surveys (id, user_id, reason, improve, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            sid,
            (user or {}).get("user_id") or "",
            (req.reason or "").strip()[:2000],
            (req.improve or "").strip()[:2000],
            _utc_now(),
        ),
    )
    return {"ok": True, "id": sid}


def _delete_user_data(email: str, user_id: str) -> Dict[str, int]:
    """Wipe all Sparlio rows for this user. Safe to call multiple times."""
    counts: Dict[str, int] = {}
    # user_lists by email or user_id
    for q, params in (
        ("DELETE FROM user_lists WHERE email = ? OR user_id = ?", (email, user_id)),
        ("DELETE FROM user_locations WHERE user_id = ?", (user_id,)),
        (
            "DELETE FROM orders WHERE user_id = ? OR user_email_or_phone = ?",
            (user_id, email),
        ),
    ):
        try:
            _db_exec(q, params)
            counts[q.split()[2]] = counts.get(q.split()[2], 0) + 1
        except Exception as exc:
            logger.warning("delete skip %s: %s", q, exc)
    try:
        _db_exec("DELETE FROM saved_recipes WHERE user_id = ?", (user_id,))
    except Exception:
        pass
    _db_exec("DELETE FROM users WHERE email = ?", (email,))
    counts["users"] = 1
    return counts


@router.post("/delete-account")
async def support_delete_account(
    req: DeleteAccountReq,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    user = require_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    if not req.confirmed:
        raise HTTPException(400, "Bitte die Löschung ausdrücklich bestätigen.")
    confirm = (req.confirm_text or "").strip().upper()
    if confirm not in ("LÖSCHEN", "LOESCHEN", "DELETE"):
        raise HTTPException(400, 'Bitte zur Bestätigung „LÖSCHEN“ eingeben.')

    email = user["email"]
    user_id = user["user_id"] or email
    counts = _delete_user_data(email, user_id)

    try:
        await send_email(
            email,
            "sparlio. — dein Konto wurde gelöscht",
            (
                f"<div style='font-family:system-ui,sans-serif;color:#163020'>"
                f"<h2>Konto gelöscht</h2>"
                f"<p>Dein sparlio.-Konto und die zugehörigen Daten (Listen, Bestellungen, Profil) "
                f"wurden unwiderruflich entfernt.</p>"
                f"<p>Wenn du dich später erneut mit derselben E-Mail registrierst, startest du mit einem leeren Konto.</p>"
                f"</div>"
            ),
            "Dein sparlio.-Konto und zugehörige Daten wurden unwiderruflich gelöscht.",
        )
    except Exception:
        pass

    return {"ok": True, "deleted": True, "counts": counts}
