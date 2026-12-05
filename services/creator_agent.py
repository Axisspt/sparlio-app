"""
Dedicated creator agent — mostly programmed (inbox, report, send email).
AI API is optional for free-form chat when local intents don't match.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("sparlio.creator_agent")


HELP_TEXT = """Boss — I'm your dedicated Creator assistant (programmed desk + optional AI).

I can:
• show / inbox / report — list who sent what
• open <id> — detail one inquiry (e.g. open T-ABC123)
• send <id>: <your answer> — email them a formal letter (Dear… / Yours sincerely, Creator)
• send to <email>: <answer> — same, by contact email
• status / briefing — Ops + Product pulse

Examples:
  show inbox
  send T-1A2B3C4D5E: Thanks for reporting the Liste glitch — it's fixed.
  send to user@example.com: We shipped your suggestion.

Inbox + email sending work without an AI API. Free-form chat uses AI when keys are configured."""


def _find_inquiry(inquiry_id: str = "", email: str = "") -> Optional[Dict[str, Any]]:
    from services.creator_inquiries import unified_inquiries

    items = unified_inquiries(120)
    iid = (inquiry_id or "").strip()
    em = (email or "").strip().lower()
    if iid:
        for it in items:
            if str(it.get("id") or "") == iid:
                return it
        # partial match
        for it in items:
            if iid.lower() in str(it.get("id") or "").lower():
                return it
    if em:
        for it in items:
            if (it.get("email") or "").strip().lower() == em and it.get("can_reply"):
                return it
    return None


def format_inbox_report(limit: int = 25) -> str:
    from services.creator_inquiries import unified_inquiries

    items = unified_inquiries(limit)
    if not items:
        return "Inbox empty — no contact tickets, ratings, or suggestions yet."
    open_n = sum(1 for x in items if (x.get("status") or "open") == "open")
    lines = [f"Inbox report — {len(items)} items ({open_n} open):", ""]
    for i, r in enumerate(items, 1):
        who = (r.get("email") or r.get("name") or r.get("user_id") or "anonymous").strip()
        reply = "✉" if r.get("can_reply") else "·"
        lines.append(
            f"{i}. {reply} [{r.get('kind')}] {r.get('id')} · {who}\n"
            f"   {r.get('category')}: {str(r.get('message') or '')[:140]}\n"
            f"   status={r.get('status')}"
        )
    lines.append("")
    lines.append('Command: send <id>: <answer>   or   open <id>')
    return "\n".join(lines)


def format_inquiry_detail(row: Dict[str, Any]) -> str:
    who = (row.get("email") or row.get("name") or "anonymous").strip()
    parts = [
        f"Inquiry {row.get('id')}",
        f"From: {who}",
        f"Kind: {row.get('kind')} · {row.get('category')}",
        f"Status: {row.get('status')}",
        f"Can email-reply: {'yes' if row.get('can_reply') else 'no'}",
        "",
        "Message:",
        str(row.get("message") or ""),
    ]
    if row.get("staff_reply"):
        parts.extend(["", "Already replied:", str(row.get("staff_reply"))[:500]])
    if row.get("can_reply"):
        parts.extend(["", f'send {row.get("id")}: <your answer here>'])
    return "\n".join(parts)


async def execute_send(
    *,
    inquiry_id: str = "",
    email: str = "",
    answer: str,
    lang: str = "de",
) -> Dict[str, Any]:
    from services.creator_inquiries import reply_to_inquiry, store_outbound_reply_note
    from services.creator_mail import formal_letter, default_subject

    answer = (answer or "").strip()
    if len(answer) < 2:
        return {"ok": False, "error": "Answer text too short."}

    row = _find_inquiry(inquiry_id, email)
    if not row and email:
        # Direct email even without ticket — still formal letter
        from auth_api import send_email

        name = email.split("@")[0]
        plain, html = formal_letter(body=answer, name=name, lang=lang)
        subj = default_subject(lang=lang)
        channel = await send_email(email.strip().lower(), subj, html, plain)
        store_outbound_reply_note("direct", email, answer)
        return {
            "ok": True,
            "to": email.strip().lower(),
            "delivery": channel,
            "kind": "direct",
            "preview": plain[:400],
        }

    if not row:
        return {"ok": False, "error": f"Inquiry not found ({inquiry_id or email}). Try: show inbox"}

    if not row.get("can_reply") and not row.get("email"):
        return {
            "ok": False,
            "error": f"{row.get('id')} has no contact email — can't send. Pick a contact ticket.",
        }

    name = (row.get("name") or "").strip() or (row.get("email") or "there").split("@")[0]
    plain, _html = formal_letter(body=answer, name=name, lang=lang)
    subj = default_subject(
        ticket_id=str(row.get("id") or ""),
        category=str(row.get("category") or ""),
        lang=lang,
    )
    result = await reply_to_inquiry(
        str(row.get("id")),
        reply_text=plain,
        subject=subj,
    )
    store_outbound_reply_note(
        result.get("id") or str(row.get("id")),
        result.get("to") or "",
        answer,
    )
    result["preview"] = plain[:400]
    return result


def parse_local_intent(message: str) -> Optional[Dict[str, Any]]:
    """
    Return a structured intent dict, or None → fall through to AI (if any).
    """
    raw = (message or "").strip()
    if not raw:
        return None
    text = raw
    low = text.lower().strip()

    if low in ("help", "hilfe", "?", "commands", "what can you do"):
        return {"intent": "help"}

    if any(
        low == k or low.startswith(k + " ")
        for k in (
            "show",
            "inbox",
            "list",
            "report",
            "what's new",
            "whats new",
            "zeige",
            "posteingang",
            "bericht",
        )
    ) or low in ("show inbox", "list inquiries", "who wrote", "who sent"):
        if "open" in low:
            pass  # fall to open parser
        else:
            return {"intent": "inbox"}

    if low in ("status", "briefing", "ops", "product pulse", "melde dich"):
        return {"intent": "briefing"}

    # open <id>
    m = re.match(r"^(?:open|zeige|show)\s+([A-Za-z0-9_\-]+)\s*$", text, re.I)
    if m:
        return {"intent": "open", "id": m.group(1)}

    # send <id>: <answer>   OR  send to <email>: <answer>
    m = re.match(
        r"^(?:send|reply|email|schreib|antworte)\s+(?:to\s+)?([^\s:]+)\s*[:\-]\s*(.+)$",
        text,
        re.I | re.S,
    )
    if m:
        target = m.group(1).strip()
        answer = m.group(2).strip()
        if "@" in target:
            return {"intent": "send", "email": target.lower(), "answer": answer}
        return {"intent": "send", "id": target, "answer": answer}

    # Natural-ish: "send this to T-xxx: ..." already covered
    # "tell user@x that ..."
    m = re.match(
        r"^(?:tell|schreib)\s+(\S+@\S+)\s+(?:that|dass|:)\s*(.+)$",
        text,
        re.I | re.S,
    )
    if m:
        return {"intent": "send", "email": m.group(1).lower(), "answer": m.group(2).strip()}

    return None


async def handle_local(
    message: str,
    *,
    lang: str = "de",
) -> Optional[Dict[str, Any]]:
    """
    Run programmed creator actions. Returns response dict or None if AI should handle.
    """
    intent = parse_local_intent(message)
    if not intent:
        # Soft match: message is only about inbox
        low = (message or "").lower()
        if any(k in low for k in ("who sent", "who wrote", "welche anfrage", "wer hat")):
            intent = {"intent": "inbox"}
        else:
            return None

    kind = intent["intent"]
    if kind == "help":
        return {"ok": True, "reply": HELP_TEXT, "engine": "creator_local", "action": "help"}

    if kind == "inbox":
        return {
            "ok": True,
            "reply": format_inbox_report(30),
            "engine": "creator_local",
            "action": "inbox",
        }

    if kind == "open":
        row = _find_inquiry(intent.get("id") or "")
        if not row:
            return {
                "ok": True,
                "reply": f"No inquiry matching {intent.get('id')}. Try: show inbox",
                "engine": "creator_local",
                "action": "open",
            }
        return {
            "ok": True,
            "reply": format_inquiry_detail(row),
            "engine": "creator_local",
            "action": "open",
            "inquiry": row,
        }

    if kind == "briefing":
        # Lightweight programmed briefing without FastAPI deps
        from services.creator_inquiries import unified_inquiries
        import ai_manager

        items = unified_inquiries(15)
        slots = ai_manager.configured_slots()
        active = [k for k, v in slots.items() if v]
        lines = [
            "Programmed briefing (no AI required):",
            f"• AI keys configured: {', '.join(active) if active else 'none — chat fallback uses local commands only'}",
            f"• Inquiries loaded: {len(items)}",
        ]
        for r in items[:5]:
            who = r.get("email") or r.get("name") or "anon"
            lines.append(f"  – {r.get('id')} {who}: {str(r.get('message') or '')[:80]}")
        lines.append("")
        lines.append("Say: show inbox   or   send <id>: <answer>")
        return {
            "ok": True,
            "reply": "\n".join(lines),
            "engine": "creator_local",
            "action": "briefing",
        }

    if kind == "send":
        result = await execute_send(
            inquiry_id=intent.get("id") or "",
            email=intent.get("email") or "",
            answer=intent.get("answer") or "",
            lang=lang,
        )
        if not result.get("ok"):
            return {
                "ok": True,
                "reply": f"Send failed: {result.get('error')}",
                "engine": "creator_local",
                "action": "send_error",
            }
        preview = result.get("preview") or ""
        return {
            "ok": True,
            "reply": (
                f"Sent formal email to {result.get('to')} "
                f"(via {result.get('delivery') or 'email'}).\n\nPreview:\n{preview}"
            ),
            "engine": "creator_local",
            "action": "send",
            "mail": result,
        }

    return None
