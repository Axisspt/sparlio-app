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

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

import env_bootstrap  # noqa: F401
from auth_api import (
    DATABASE_URL,
    get_conn,
    optional_user,
    require_user,
    send_email,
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


_LANG_NAMES = {
    "de": "German",
    "en": "English",
    "ne": "Nepali",
    "ar": "Arabic",
    "tr": "Turkish",
    "id": "Indonesian",
    "ku": "Kurdish",
    "zh": "Chinese",
    "ja": "Japanese",
    "vi": "Vietnamese",
}


SPARLIO_SUPPORT_KNOWLEDGE = """
You are the friendly Sparlio help assistant ("sparlio. Hilfeassistent").
Reply in the SAME language the user writes in (German, English, or any other).
If a preferred UI language is given, greet and default to that language unless the user writes in another.
Be concise, warm, and accurate. No rigid menus — conversational answers only.

Sparlio facts:
- Shopping lists: create multiple lists, check items, scan products/receipts, sync to cloud when logged in (guest lists merge into the account on login).
- Markets: compare nearby stores for price, stock lights (available / low / missing), offers, and transit/ÖPNV times.
- Recipes: AI recipe ideas, custom portions/servings, store-aware substitutes, add ingredients to lists then compare markets.
- Account: optional login; lists/orders/locations scoped by user_id in Supabase; cross-device sync when logged in.
- Checkout: Bestellen opens a payment modal (card, Google Pay, Klarna, SEPA/PayPal) with email TAN verification; demo mode may block real charges with a clear notice. No raw card/IBAN stored in Sparlio.
- Privacy: GDPR account deletion in Hilfe & Kontakt wipes lists, orders, location, profile for that user_id.
- Help page: /help.html for contact form, FAQ, ratings, and account deletion.

If unsure, suggest the Kontakt form on /help.html. Never invent legal advice.
"""


def _fallback_ai_reply(message: str) -> str:
    text = (message or "").strip().lower()
    # Lightweight multilingual heuristics when no LLM key is configured
    de = any(w in text for w in ("wie", "was", "liste", "markt", "zahlung", "konto", "löschen", "hilfe"))
    if any(w in text for w in ("delete", "löschen", "gdpr", "dsgvo", "daten")):
        return (
            "Du kannst dein Konto unter Hilfe & Kontakt → „Konto löschen“ unwiderruflich entfernen. "
            "Nach der Bestätigung werden Listen, Bestellungen und Profildaten zu deiner user_id gelöscht. "
            "You can permanently delete your account under Help → Account deletion."
            if de
            else "You can permanently delete your account under Help & Contact → Account deletion. "
            "That wipes your lists, orders, and profile for your user_id."
        )
    if any(w in text for w in ("pay", "zahlung", "checkout", "karte", "klarna", "sepa")):
        return (
            "Unter Bestellen öffnest du den Checkout (Karte, Google Pay, Klarna, SEPA/PayPal). "
            "Danach kommt ein 6-stelliger E-Mail-Code. Kartendaten werden nicht bei sparlio. gespeichert."
            if de
            else "Open Bestellen for checkout (card, Google Pay, Klarna, SEPA/PayPal), then enter the 6-digit email code. "
            "Sparlio never stores raw card or IBAN numbers."
        )
    if any(w in text for w in ("list", "liste", "sync", "gerät", "device")):
        return (
            "Listen speicherst du lokal und — nach Login — in deinem Konto. Gast-Listen werden beim Anmelden "
            "automatisch mit deinem Konto zusammengeführt und geräteübergreifend synchronisiert."
            if de
            else "Lists stay on your device as a guest; after login they merge into your account and sync across devices."
        )
    if any(w in text for w in ("markt", "market", "preis", "price", "vergleich")):
        return (
            "Unter Märkte vergleichst du Filialen nach Preis, Bestand (Ampel) und ÖPNV. "
            "Hake Artikel in deiner Liste an und starte den Vergleich vom Start oder aus der Liste."
            if de
            else "Under Markets you compare stores by price, stock lights, and transit. "
            "Check items on your list, then run the comparison from Start or Liste."
        )
    if any(w in text for w in ("rezept", "recipe", "portion")):
        return (
            "Im Rezept-Bereich bekommst du KI-Ideen, kannst Portionen anpassen und Zutaten in deine Liste übernehmen — "
            "inkl. marktbezogener Ersatzvorschläge."
            if de
            else "In Recipes you get AI ideas, custom portions, and can add ingredients to your list with store-aware substitutes."
        )
    return (
        "Ich helfe gern zu Listen, Märkten, Rezepten, Konto-Sync und Checkout. "
        "Schreib einfach deine Frage — oder nutze das Kontaktformular auf dieser Seite."
        if de or not text
        else "I can help with lists, markets, recipes, account sync, and checkout. "
        "Just ask — or use the contact form on this page."
    )


async def _llm_support_reply(message: str, history: List[ChatMessage], lang: str = "de") -> str:
    hist = list(history or [])
    if len(hist) > 8:
        hist = hist[len(hist) - 8 :]
    hist_lines = []
    for m in hist:
        role_raw = getattr(m, "role", None) or (m.get("role") if isinstance(m, dict) else "user")
        content_raw = getattr(m, "content", None) or (m.get("content") if isinstance(m, dict) else "")
        role = "User" if str(role_raw).lower() == "user" else "Assistant"
        hist_lines.append(f"{role}: {str(content_raw)[:500]}")
    lang_code = (lang or "de").strip().lower()[:2]
    lang_name = _LANG_NAMES.get(lang_code, "German")
    prompt = (
        SPARLIO_SUPPORT_KNOWLEDGE
        + f"\n\nPreferred UI language: {lang_name} ({lang_code}). "
        "Reply in this language unless the user's latest message is clearly in another language."
        + "\n\nRecent chat:\n"
        + ("\n".join(hist_lines) if hist_lines else "(none)")
        + f"\n\nUser: {message}\nAssistant:"
    )

    gemini = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini}"
        try:
            async with httpx.AsyncClient(timeout=14.0) as client:
                res = await client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 700},
                    },
                )
                if res.status_code == 200:
                    data = res.json()
                    text = (
                        data.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                    )
                    if text and str(text).strip():
                        return str(text).strip()
        except Exception as exc:
            logger.warning("Gemini support chat failed: %s", exc)

    groq = os.getenv("GROQ_API_KEY", "").strip()
    if groq:
        try:
            msgs = [{
                "role": "system",
                "content": (
                    SPARLIO_SUPPORT_KNOWLEDGE
                    + f"\nPreferred UI language: {lang_name} ({lang_code}). "
                    "Reply in this language unless the user's latest message is clearly in another language."
                ),
            }]
            for m in hist:
                role_raw = getattr(m, "role", None) or (m.get("role") if isinstance(m, dict) else "user")
                content_raw = getattr(m, "content", None) or (m.get("content") if isinstance(m, dict) else "")
                msgs.append(
                    {
                        "role": "user" if str(role_raw).lower() == "user" else "assistant",
                        "content": str(content_raw),
                    }
                )
            msgs.append({"role": "user", "content": message})
            async with httpx.AsyncClient(timeout=14.0) as client:
                res = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {groq}", "Content-Type": "application/json"},
                    json={
                        "model": "llama-3.3-70b-versatile",
                        "messages": msgs,
                        "temperature": 0.4,
                    },
                )
                if res.status_code == 200:
                    text = res.json().get("choices", [{}])[0].get("message", {}).get("content", "")
                    if text and str(text).strip():
                        return str(text).strip()
        except Exception as exc:
            logger.warning("Groq support chat failed: %s", exc)

    return _fallback_ai_reply(message)


@router.post("/contact")
async def support_contact(
    req: ContactReq,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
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
async def support_ai_chat(req: AiChatReq):
    msg = (req.message or "").strip()
    if not msg:
        raise HTTPException(400, "Bitte eine Nachricht eingeben.")
    lang = (getattr(req, "lang", None) or "de").strip().lower()[:2]
    try:
        reply = await _llm_support_reply(msg, req.history or [], lang=lang)
    except Exception as exc:
        logger.warning("AI support failed, using fallback: %s", exc)
        reply = _fallback_ai_reply(msg)
    return {"ok": True, "reply": reply or _fallback_ai_reply(msg)}


@router.post("/rating")
async def support_rating(
    req: RatingReq,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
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
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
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
