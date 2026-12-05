"""
Unified creator inquiry feed: contact tickets, ratings, FAB feedback, exit surveys.
Reply path emails the user's contact address. Creator-only consumers.
"""
from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("sparlio.creator_inquiries")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_reply_columns() -> None:
    """Add staff reply columns to support_tickets when missing."""
    try:
        from support_api import _db_exec, ensure_support_tables, _is_pg

        ensure_support_tables()
        # Best-effort ALTERs — ignore "already exists"
        alters = [
            "ALTER TABLE support_tickets ADD COLUMN status TEXT NOT NULL DEFAULT 'open'",
            "ALTER TABLE support_tickets ADD COLUMN staff_reply TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE support_tickets ADD COLUMN replied_at TEXT NOT NULL DEFAULT ''",
        ]
        for sql in alters:
            try:
                _db_exec(sql)
            except Exception:
                pass
        if _is_pg():
            # Postgres may need different default handling; ignore failures
            pass
    except Exception as exc:
        logger.warning("ensure_reply_columns: %s", exc)


def list_contact_tickets(limit: int = 50) -> List[Dict[str, Any]]:
    ensure_reply_columns()
    try:
        from support_api import _db_exec

        rows = _db_exec(
            """
            SELECT id, name, email, category, message, user_id, created_at,
                   COALESCE(status, 'open') AS status,
                   COALESCE(staff_reply, '') AS staff_reply,
                   COALESCE(replied_at, '') AS replied_at
            FROM support_tickets
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (max(1, min(200, limit)),),
            fetch="all",
        ) or []
        out = []
        for r in rows:
            out.append(
                {
                    "id": r.get("id"),
                    "kind": "contact",
                    "channel": "help_contact",
                    "name": r.get("name") or "",
                    "email": r.get("email") or "",
                    "category": r.get("category") or "",
                    "message": r.get("message") or "",
                    "user_id": r.get("user_id") or "",
                    "created_at": r.get("created_at"),
                    "status": r.get("status") or "open",
                    "staff_reply": r.get("staff_reply") or "",
                    "replied_at": r.get("replied_at") or "",
                    "can_reply": bool(r.get("email")),
                }
            )
        return out
    except Exception as exc:
        logger.warning("list_contact_tickets: %s", exc)
        return []


def list_ratings(limit: int = 40) -> List[Dict[str, Any]]:
    try:
        from support_api import _db_exec

        rows = _db_exec(
            """
            SELECT id, user_id, stars, comment, source, created_at
            FROM app_feedback
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (max(1, min(200, limit)),),
            fetch="all",
        ) or []
        out = []
        for r in rows:
            out.append(
                {
                    "id": r.get("id"),
                    "kind": "rating",
                    "channel": r.get("source") or "rating",
                    "name": "",
                    "email": "",
                    "category": f"★{r.get('stars') or 0}",
                    "message": r.get("comment") or "",
                    "user_id": r.get("user_id") or "",
                    "created_at": r.get("created_at"),
                    "status": "closed" if not (r.get("comment") or "").strip() else "open",
                    "staff_reply": "",
                    "replied_at": "",
                    "can_reply": False,
                    "stars": r.get("stars"),
                }
            )
        return out
    except Exception as exc:
        logger.warning("list_ratings: %s", exc)
        return []


def list_exit_surveys(limit: int = 20) -> List[Dict[str, Any]]:
    try:
        from support_api import _db_exec

        rows = _db_exec(
            """
            SELECT id, user_id, reason, improve, created_at
            FROM exit_surveys
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (max(1, min(100, limit)),),
            fetch="all",
        ) or []
        out = []
        for r in rows:
            msg = (r.get("reason") or "").strip()
            improve = (r.get("improve") or "").strip()
            if improve:
                msg = (msg + " | Verbesserung: " + improve).strip(" |")
            out.append(
                {
                    "id": r.get("id"),
                    "kind": "exit_survey",
                    "channel": "exit_survey",
                    "name": "",
                    "email": "",
                    "category": "Verlassen / Verbesserung",
                    "message": msg,
                    "user_id": r.get("user_id") or "",
                    "created_at": r.get("created_at"),
                    "status": "open",
                    "staff_reply": "",
                    "replied_at": "",
                    "can_reply": False,
                }
            )
        return out
    except Exception as exc:
        logger.warning("list_exit_surveys: %s", exc)
        return []


def list_fab_feedback(limit: int = 40) -> List[Dict[str, Any]]:
    try:
        from services.admin_store import admin_store

        rows = admin_store.list_feedback(limit)
        out = []
        for r in rows:
            meta = r.get("meta") or {}
            kind = str(meta.get("kind") or "feedback")
            contact = str(meta.get("email") or meta.get("contact") or "").strip()
            out.append(
                {
                    "id": f"fab_{r.get('id')}",
                    "kind": "suggestion" if kind in ("idea", "suggestion") else kind,
                    "channel": "fab_feedback",
                    "name": str(meta.get("name") or ""),
                    "email": contact,
                    "category": kind,
                    "message": r.get("message") or "",
                    "user_id": str(meta.get("user_id") or ""),
                    "created_at": r.get("created_at"),
                    "status": "open",
                    "staff_reply": "",
                    "replied_at": "",
                    "can_reply": bool(contact and "@" in contact),
                    "stars": r.get("rating"),
                    "page": r.get("page") or "",
                }
            )
        return out
    except Exception as exc:
        logger.warning("list_fab_feedback: %s", exc)
        return []


def unified_inquiries(limit: int = 60) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    items.extend(list_contact_tickets(limit))
    items.extend(list_ratings(limit // 2 or 20))
    items.extend(list_exit_surveys(15))
    items.extend(list_fab_feedback(limit // 2 or 20))

    def _sort_key(row: Dict[str, Any]):
        ts = row.get("created_at")
        if isinstance(ts, (int, float)):
            return float(ts)
        if isinstance(ts, str) and ts:
            try:
                return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
            except Exception:
                return 0.0
        return 0.0

    items.sort(key=_sort_key, reverse=True)
    return items[: max(1, min(200, limit))]


def inquiries_prompt_digest(limit: int = 15) -> str:
    """Short digest for creator AI context (who sent what)."""
    rows = unified_inquiries(limit)
    if not rows:
        return "No inquiries yet."
    lines = []
    for r in rows:
        who = (r.get("email") or r.get("name") or r.get("user_id") or "anonymous").strip()
        lines.append(
            f"- [{r.get('kind')}|{r.get('id')}] {who} · {r.get('category')}: "
            f"{str(r.get('message') or '')[:160]} (status={r.get('status')})"
        )
    return "\n".join(lines)


async def reply_to_inquiry(
    inquiry_id: str,
    *,
    reply_text: str,
    subject: str = "",
) -> Dict[str, Any]:
    """
    Email the user's contact address with the boss reply.
    Supports support ticket ids (T-…) and fab items with email in meta.
    """
    from auth_api import send_email

    text = (reply_text or "").strip()
    if len(text) < 2:
        raise ValueError("Reply text too short.")
    inquiry_id = (inquiry_id or "").strip()
    if not inquiry_id:
        raise ValueError("Missing inquiry id.")

    ensure_reply_columns()

    # --- Support ticket ---
    if inquiry_id.startswith("T-") or not inquiry_id.startswith("fab_"):
        try:
            from support_api import _db_exec

            row = _db_exec(
                "SELECT id, name, email, category, message FROM support_tickets WHERE id = ?",
                (inquiry_id,),
                fetch="one",
            )
        except Exception:
            row = None
        if row and row.get("email"):
            to_email = str(row["email"]).strip().lower()
            name = (row.get("name") or to_email.split("@")[0]).strip()
            cat = row.get("category") or "Support"
            subj = (subject or "").strip() or f"sparlio. — Antwort auf dein Anliegen ({inquiry_id})"
            html = (
                f"<div style='font-family:system-ui,sans-serif;color:#163020'>"
                f"<h2>Hallo {name},</h2>"
                f"<p>hier die Antwort zu deinem Anliegen "
                f"<strong>{cat}</strong> (Ticket <strong>{inquiry_id}</strong>):</p>"
                f"<div style='white-space:pre-wrap;background:#f4f7f2;padding:12px;border-radius:12px'>"
                f"{text}</div>"
                f"<p style='font-size:12px;color:#64748b;margin-top:16px'>Deine ursprüngliche Nachricht:<br/>"
                f"{(row.get('message') or '')[:1500]}</p>"
                f"<p style='font-size:12px;color:#94a3b8'>— sparlio.</p></div>"
            )
            channel = await send_email(to_email, subj, html, f"Hallo {name},\n\n{text}\n\n— sparlio. ({inquiry_id})")
            try:
                _db_exec(
                    """
                    UPDATE support_tickets
                    SET status = ?, staff_reply = ?, replied_at = ?
                    WHERE id = ?
                    """,
                    ("replied", text[:4000], _utc_now(), inquiry_id),
                )
            except Exception as exc:
                logger.warning("ticket reply persist failed: %s", exc)
            return {
                "ok": True,
                "id": inquiry_id,
                "to": to_email,
                "delivery": channel,
                "kind": "contact",
            }

    # --- FAB feedback with contact email in meta ---
    if inquiry_id.startswith("fab_"):
        raw_id = inquiry_id.replace("fab_", "", 1)
        try:
            from services.admin_store import admin_store

            items = admin_store.list_feedback(200)
            match = None
            for it in items:
                if str(it.get("id")) == str(raw_id):
                    match = it
                    break
            if match:
                meta = match.get("meta") or {}
                to_email = str(meta.get("email") or meta.get("contact") or "").strip().lower()
                if to_email and re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", to_email):
                    name = str(meta.get("name") or to_email.split("@")[0])
                    subj = (subject or "").strip() or "sparlio. — Antwort auf dein Feedback"
                    html = (
                        f"<div style='font-family:system-ui,sans-serif;color:#163020'>"
                        f"<h2>Hallo {name},</h2>"
                        f"<p>danke für dein Feedback. Hier unsere Antwort:</p>"
                        f"<div style='white-space:pre-wrap;background:#f4f7f2;padding:12px;border-radius:12px'>"
                        f"{text}</div>"
                        f"<p style='font-size:12px;color:#64748b;margin-top:16px'>Dein Feedback:<br/>"
                        f"{(match.get('message') or '')[:1500]}</p>"
                        f"<p style='font-size:12px;color:#94a3b8'>— sparlio.</p></div>"
                    )
                    channel = await send_email(
                        to_email, subj, html, f"Hallo {name},\n\n{text}\n\n— sparlio."
                    )
                    try:
                        admin_store.add_log(
                            message=f"Creator replied to fab_{raw_id} → {to_email}",
                            level="info",
                            kind="creator_reply",
                            meta={"inquiry_id": inquiry_id},
                        )
                    except Exception:
                        pass
                    return {
                        "ok": True,
                        "id": inquiry_id,
                        "to": to_email,
                        "delivery": channel,
                        "kind": "fab_feedback",
                    }
        except Exception as exc:
            logger.warning("fab reply failed: %s", exc)

    raise ValueError("Inquiry not found or has no contact email to reply to.")


def store_outbound_reply_note(inquiry_id: str, to_email: str, preview: str) -> None:
    try:
        from services.admin_store import admin_store

        admin_store.add_log(
            message=f"Replied {inquiry_id} → {to_email}: {preview[:200]}",
            level="info",
            kind="creator_reply",
            meta={"inquiry_id": inquiry_id, "to": to_email},
        )
    except Exception:
        pass
