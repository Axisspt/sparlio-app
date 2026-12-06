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


def _ensure_column(cur, table: str, column: str, typedef: str) -> None:
    if _is_pg():
        cur.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {typedef}")
    else:
        cols = {r[1] for r in cur.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {typedef}")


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
        _ensure_column(cur, "support_tickets", "status", "TEXT DEFAULT 'open'")
        _ensure_column(cur, "support_tickets", "updated_at", "TEXT DEFAULT ''")
        _ensure_column(cur, "support_tickets", "closed_at", "TEXT DEFAULT ''")
        _ensure_column(cur, "support_tickets", "pinned", "INTEGER DEFAULT 0")
        _ensure_column(cur, "support_tickets", "priority", "INTEGER DEFAULT 3")
        _ensure_column(cur, "support_tickets", "assigned_agent", "TEXT DEFAULT ''")
        _ensure_column(cur, "support_tickets", "unread_staff", "INTEGER DEFAULT 1")
        _ensure_column(cur, "support_tickets", "unread_user", "INTEGER DEFAULT 0")
        _ensure_column(cur, "support_tickets", "display_name", "TEXT DEFAULT ''")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS support_ticket_messages (
                id TEXT PRIMARY KEY,
                ticket_id TEXT NOT NULL,
                sender TEXT NOT NULL DEFAULT 'user',
                body TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                meta_json TEXT NOT NULL DEFAULT '{}'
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


class InquiryMessageIn(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)
    email: str = ""  # guest claim: must match ticket email


class InquiryCloseIn(BaseModel):
    email: str = ""


class ChatMessage(BaseModel):
    role: str = "user"
    content: str


def _ticket_row(ticket_id: str) -> Optional[Dict[str, Any]]:
    return _db_exec(
        "SELECT * FROM support_tickets WHERE id = ?",
        (ticket_id,),
        fetch="one",
    )


def _ticket_messages(ticket_id: str, limit: int = 200) -> List[Dict[str, Any]]:
    limit = max(1, min(500, int(limit)))
    rows = _db_exec(
        "SELECT id, ticket_id, sender, body, created_at, meta_json FROM support_ticket_messages "
        "WHERE ticket_id = ? ORDER BY created_at ASC LIMIT ?",
        (ticket_id, limit),
        fetch="all",
    ) or []
    out = []
    for r in rows:
        meta = {}
        try:
            meta = json.loads(r.get("meta_json") or "{}")
        except Exception:
            meta = {}
        out.append(
            {
                "id": r.get("id"),
                "ticket_id": r.get("ticket_id"),
                "sender": r.get("sender") or "user",
                "body": r.get("body") or "",
                "created_at": r.get("created_at"),
                "meta": meta,
            }
        )
    return out


def _add_ticket_message(
    ticket_id: str,
    sender: str,
    body: str,
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    mid = "m_" + uuid.uuid4().hex[:12]
    now = _utc_now()
    _db_exec(
        "INSERT INTO support_ticket_messages (id, ticket_id, sender, body, created_at, meta_json) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            mid,
            ticket_id,
            (sender or "user")[:32],
            (body or "")[:4000],
            now,
            json.dumps(meta or {}, ensure_ascii=False),
        ),
    )
    _db_exec(
        "UPDATE support_tickets SET updated_at = ? WHERE id = ?",
        (now, ticket_id),
    )
    return {
        "id": mid,
        "ticket_id": ticket_id,
        "sender": sender,
        "body": body,
        "created_at": now,
        "meta": meta or {},
    }


async def post_staff_message(
    ticket_id: str,
    body: str,
    meta: Optional[Dict[str, Any]] = None,
    *,
    notify_email: bool = True,
) -> Dict[str, Any]:
    """
    Creator/staff → customer direction of the 2-way inquiry chat.
    Marks unread_user so Help/inquiry UI can surface new replies.
    """
    ensure_support_tables()
    ticket = _ticket_row(ticket_id)
    if not ticket:
        raise ValueError("ticket not found")
    text = (body or "").strip()
    if not text:
        raise ValueError("empty body")
    msg = _add_ticket_message(ticket_id, "staff", text, meta=meta or {})
    now = _utc_now()
    _db_exec(
        "UPDATE support_tickets SET unread_staff = 0, unread_user = 1, updated_at = ? WHERE id = ?",
        (now, ticket_id),
    )
    if notify_email:
        to_email = (ticket.get("email") or "").strip().lower()
        if to_email and "@" in to_email:
            chat_url = f"/inquiry.html?id={ticket_id}"
            try:
                from auth_api import send_email

                await send_email(
                    to_email,
                    "Neue Antwort zu deiner sparlio. Anfrage",
                    (
                        f"<p>Hallo{((' ' + (ticket.get('name') or '').strip()) if ticket.get('name') else '')},</p>"
                        f"<p>Support hat auf deine Anfrage <strong>{ticket_id}</strong> geantwortet.</p>"
                        f"<p><a href=\"{chat_url}\">Chat öffnen</a></p>"
                        f"<blockquote style=\"border-left:3px solid #163020;padding-left:12px;color:#334155\">"
                        f"{text[:800]}</blockquote>"
                        f"<p>sparlio. Support</p>"
                    ),
                    (
                        f"Neue Antwort zu {ticket_id}\n\n{text[:800]}\n\n"
                        f"Chat: {chat_url}\n"
                    ),
                )
            except Exception:
                pass
    return msg


def mark_ticket_read_for_user(ticket_id: str) -> None:
    _db_exec(
        "UPDATE support_tickets SET unread_user = 0 WHERE id = ?",
        (ticket_id,),
    )


def _can_access_ticket(
    ticket: Dict[str, Any],
    user: Optional[Dict[str, Any]],
    email_claim: str = "",
) -> bool:
    if not ticket:
        return False
    t_email = (ticket.get("email") or "").strip().lower()
    t_uid = (ticket.get("user_id") or "").strip()
    claim = (email_claim or "").strip().lower()
    if user:
        u_email = (user.get("email") or "").strip().lower()
        u_uid = (user.get("user_id") or "").strip()
        if u_email and u_email == t_email:
            return True
        if u_uid and t_uid and u_uid == t_uid:
            return True
    if claim and claim == t_email:
        return True
    return False


def _display_name_for(ticket: Dict[str, Any]) -> str:
    name = (ticket.get("display_name") or ticket.get("name") or "").strip()
    if name:
        return name
    email = (ticket.get("email") or "").strip()
    if "@" in email:
        local = email.split("@", 1)[0].replace(".", " ").replace("_", " ").strip()
        return local[:1].upper() + local[1:] if local else email
    return email or (ticket.get("id") or "Kunde")


def _public_ticket(ticket: Dict[str, Any], include_messages: bool = False) -> Dict[str, Any]:
    msgs = _ticket_messages(str(ticket.get("id"))) if include_messages else []
    last_preview = (ticket.get("message") or "")[:120]
    last_at = ticket.get("updated_at") or ticket.get("created_at")
    if include_messages and msgs:
        last_preview = (msgs[-1].get("body") or "")[:120]
        last_at = msgs[-1].get("created_at") or last_at
    try:
        priority = int(ticket.get("priority") if ticket.get("priority") is not None else 3)
    except Exception:
        priority = 3
    priority = max(1, min(5, priority))
    out = {
        "id": ticket.get("id"),
        "name": ticket.get("name") or "",
        "display_name": _display_name_for(ticket),
        "email": ticket.get("email") or "",
        "category": ticket.get("category") or "",
        "status": (ticket.get("status") or "open").lower(),
        "message": ticket.get("message") or "",
        "preview": last_preview,
        "created_at": ticket.get("created_at"),
        "updated_at": last_at,
        "closed_at": ticket.get("closed_at") or "",
        "pinned": int(ticket.get("pinned") or 0) == 1,
        "priority": priority,
        "assigned_agent": (ticket.get("assigned_agent") or "").strip().lower(),
        "unread_staff": int(ticket.get("unread_staff") or 0),
        "unread_user": int(ticket.get("unread_user") or 0),
        "chat_url": f"/inquiry.html?id={ticket.get('id')}",
    }
    if include_messages:
        out["messages"] = msgs
    return out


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
    now = _utc_now()
    _db_exec(
        """
        INSERT INTO support_tickets (
            id, name, email, category, message, user_id, created_at, status, updated_at, closed_at,
            pinned, priority, assigned_agent, unread_staff, display_name
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?, '', 0, 3, '', 1, ?)
        """,
        (ticket_id, name, email, category, message, user_id, now, now, name),
    )
    _add_ticket_message(ticket_id, "user", message, meta={"name": name, "category": category})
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
                "inquiry_chat": True,
            },
        )
    except Exception:
        pass

    chat_url = f"/inquiry.html?id={ticket_id}"
    staff_html = (
        f"<h2>Neues sparlio. Support-Ticket {ticket_id}</h2>"
        f"<p><strong>Name:</strong> {name}<br/>"
        f"<strong>E-Mail:</strong> {email}<br/>"
        f"<strong>Kategorie:</strong> {category}<br/>"
        f"<strong>user_id:</strong> {user_id or '—'}<br/>"
        f"<strong>Chat:</strong> {chat_url}</p>"
        f"<pre style='white-space:pre-wrap'>{message}</pre>"
    )
    try:
        await send_email(
            SUPPORT_INBOX,
            f"[sparlio. Support] {category} · {ticket_id}",
            staff_html,
            f"Ticket {ticket_id}\nFrom: {name} <{email}>\nCategory: {category}\nChat: {chat_url}\n\n{message}",
        )
        await send_email(
            email,
            f"sparlio. — offene Anfrage {ticket_id}",
            (
                f"<div style='font-family:system-ui,sans-serif;color:#163020'>"
                f"<h2>Danke, {name}!</h2>"
                f"<p>Dein Anliegen <strong>{category}</strong> ist als offene Anfrage "
                f"<strong>{ticket_id}</strong> angelegt. Du kannst dort weiterchatten:</p>"
                f"<p><a href='{chat_url}'>Zur Chat-Anfrage öffnen</a></p>"
                f"<p style='font-size:13px;color:#64748b'>Deine Nachricht:<br/>{message}</p>"
                f"</div>"
            ),
            f"Hallo {name}, Ticket {ticket_id} ist offen. Chat: {chat_url}",
        )
    except Exception as exc:
        logger.warning("support contact email failed: %s", exc)
    return {
        "ok": True,
        "ticket_id": ticket_id,
        "status": "open",
        "chat_url": chat_url,
    }


@router.get("/inquiries/open")
async def inquiries_open(
    email: str = "",
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    """Return the user's open inquiry (if any) — for Help page banner."""
    ensure_support_tables()
    user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    claim = (email or "").strip().lower()
    ticket = None
    if user:
        u_email = (user.get("email") or "").strip().lower()
        u_uid = (user.get("user_id") or "").strip()
        if u_uid:
            ticket = _db_exec(
                "SELECT * FROM support_tickets WHERE user_id = ? AND "
                "(status IS NULL OR status = '' OR lower(status) = 'open') "
                "ORDER BY created_at DESC LIMIT 1",
                (u_uid,),
                fetch="one",
            )
        if not ticket and u_email:
            ticket = _db_exec(
                "SELECT * FROM support_tickets WHERE lower(email) = ? AND "
                "(status IS NULL OR status = '' OR lower(status) = 'open') "
                "ORDER BY created_at DESC LIMIT 1",
                (u_email,),
                fetch="one",
            )
    if not ticket and claim:
        ticket = _db_exec(
            "SELECT * FROM support_tickets WHERE lower(email) = ? AND "
            "(status IS NULL OR status = '' OR lower(status) = 'open') "
            "ORDER BY created_at DESC LIMIT 1",
            (claim,),
            fetch="one",
        )
    if not ticket:
        return {"ok": True, "open": None}
    return {"ok": True, "open": _public_ticket(ticket, include_messages=False)}


@router.get("/inquiries/{ticket_id}")
async def inquiry_get(
    ticket_id: str,
    email: str = "",
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    ensure_support_tables()
    ticket = _ticket_row(ticket_id)
    if not ticket:
        raise HTTPException(404, "Anfrage nicht gefunden.")
    user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    if not _can_access_ticket(ticket, user, email):
        raise HTTPException(403, "Kein Zugriff auf diese Anfrage.")
    # Customer opened the thread → clear their unread badge.
    try:
        mark_ticket_read_for_user(ticket_id)
        ticket = _ticket_row(ticket_id) or ticket
    except Exception:
        pass
    return {"ok": True, "ticket": _public_ticket(ticket, include_messages=True)}


@router.get("/runtime-policy")
async def support_runtime_policy(
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    """
    Public page gates for the customer app.
    Soft-loads creator moderation when available locally; otherwise all-enabled defaults.
    """
    user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    email = (user.get("email") or "").strip().lower() if user else ""
    try:
        from creator_moderation import creator_moderation  # local Creator Ops path

        return {"ok": True, **creator_moderation.runtime_for(email or None)}
    except Exception:
        pass
    try:
        from services.creator_moderation import creator_moderation

        return {"ok": True, **creator_moderation.runtime_for(email or None)}
    except Exception:
        pass
    pages = {
        "location": {"enabled": True},
        "payment": {"enabled": True},
        "markets": {"enabled": True},
        "liste": {"enabled": True},
    }
    return {"ok": True, "pages": pages, "user_limits": {}, "status": "ok", "source": "defaults"}


@router.post("/inquiries/{ticket_id}/messages")
async def inquiry_post_message(
    ticket_id: str,
    body: InquiryMessageIn,
    request: Request,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    _enforce_public_write(request, "inquiry-msg")
    ensure_support_tables()
    ticket = _ticket_row(ticket_id)
    if not ticket:
        raise HTTPException(404, "Anfrage nicht gefunden.")
    if (ticket.get("status") or "open").lower() == "closed":
        raise HTTPException(400, "Diese Anfrage ist geschlossen.")
    user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    if not _can_access_ticket(ticket, user, body.email):
        raise HTTPException(403, "Kein Zugriff auf diese Anfrage.")
    text = (body.body or "").strip()
    if len(text) < 1:
        raise HTTPException(400, "Leere Nachricht.")
    msg = _add_ticket_message(ticket_id, "user", text)
    _db_exec(
        "UPDATE support_tickets SET unread_staff = 1, updated_at = ? WHERE id = ?",
        (_utc_now(), ticket_id),
    )
    try:
        from services.admin_store import admin_store

        admin_store.add_log(
            message=text[:500],
            level="info",
            kind="inquiry_msg",
            meta={"ticket_id": ticket_id, "sender": "user", "email": ticket.get("email")},
        )
    except Exception:
        pass
    return {"ok": True, "message": msg, "ticket": _public_ticket(_ticket_row(ticket_id) or ticket, include_messages=True)}


@router.post("/inquiries/{ticket_id}/close")
async def inquiry_close(
    ticket_id: str,
    body: InquiryCloseIn,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    ensure_support_tables()
    ticket = _ticket_row(ticket_id)
    if not ticket:
        raise HTTPException(404, "Anfrage nicht gefunden.")
    user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    if not _can_access_ticket(ticket, user, body.email):
        raise HTTPException(403, "Kein Zugriff auf diese Anfrage.")
    now = _utc_now()
    _db_exec(
        "UPDATE support_tickets SET status='closed', closed_at=?, updated_at=? WHERE id=?",
        (now, now, ticket_id),
    )
    _add_ticket_message(ticket_id, "system", "Anfrage geschlossen.", meta={"by": "user"})
    return {"ok": True, "ticket": _public_ticket(_ticket_row(ticket_id) or ticket, include_messages=True)}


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
