"""
Dedicated creator agent — mostly programmed (inbox, report, send email).
AI API is optional for free-form chat when local intents don't match.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("sparlio.creator_agent")


def _help_text() -> str:
    from services.creator_jarvis import list_capabilities

    return list_capabilities()


HELP_TEXT = ""  # resolved lazily via _help_text() so JARVIS matrix stays single-source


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

    if low in (
        "help",
        "hilfe",
        "?",
        "commands",
        "what can you do",
        "capabilities",
        "capability",
        "list commands",
    ):
        return {"intent": "help"}

    if low in (
        "systems",
        "scan",
        "jarvis",
        "system scan",
        "systems scan",
        "full status",
        "board",
    ):
        return {"intent": "systems"}

    if low in ("prioritize", "triage", "priority", "queue"):
        return {"intent": "prioritize"}

    # draft <id>
    m = re.match(r"^(?:draft|entwurf)\s+([A-Za-z0-9_\-]+)\s*$", text, re.I)
    if m:
        return {"intent": "draft", "id": m.group(1)}

    # remember: note
    m = re.match(r"^(?:remember|merke|merk dir)\s*:?\s+(.+)$", text, re.I | re.S)
    if m:
        return {"intent": "remember", "note": m.group(1).strip()}

    # open / show <ticket-id>
    m = re.match(r"^(?:open|zeige|show)\s+([A-Za-z0-9_\-]+)\s*$", text, re.I)
    if m:
        token = m.group(1)
        if token.lower() not in ("inbox", "inquiries", "mail", "all", "report"):
            return {"intent": "open", "id": token}

    if low in (
        "show inbox",
        "inbox",
        "list",
        "list inquiries",
        "report",
        "what's new",
        "whats new",
        "zeige inbox",
        "posteingang",
        "who wrote",
        "who sent",
        "show",
        "bericht",
    ) or low.startswith("show inbox") or low.startswith("list inquiry"):
        return {"intent": "inbox"}

    if low in ("status", "briefing", "ops", "product pulse", "melde dich"):
        return {"intent": "briefing"}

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
        low = (message or "").lower()
        if any(k in low for k in ("who sent", "who wrote", "welche anfrage", "wer hat")):
            intent = {"intent": "inbox"}
        elif "jarvis" in low and len(low.split()) <= 4:
            intent = {"intent": "systems"}
        else:
            return None

    kind = intent["intent"]
    if kind == "help":
        return {
            "ok": True,
            "reply": _help_text(),
            "engine": "jarvis_local",
            "action": "help",
        }

    if kind == "systems":
        from services.creator_jarvis import systems_scan

        return {
            "ok": True,
            "reply": systems_scan(),
            "engine": "jarvis_local",
            "action": "systems",
        }

    if kind == "prioritize":
        from services.creator_jarvis import prioritize_inquiries

        return {
            "ok": True,
            "reply": prioritize_inquiries(15),
            "engine": "jarvis_local",
            "action": "prioritize",
        }

    if kind == "draft":
        from services.creator_jarvis import draft_reply

        return {
            "ok": True,
            "reply": draft_reply(intent.get("id") or "", lang=lang),
            "engine": "jarvis_local",
            "action": "draft",
        }

    if kind == "remember":
        from services.persona_memory import persona_memory

        note = (intent.get("note") or "").strip()[:500]
        if note:
            persona_memory.remember(note, audience="creator", weight=1.3, meta={"tag": "jarvis"})
        return {
            "ok": True,
            "reply": f"JARVIS: noted, boss — stored preference.\n“{note}”",
            "engine": "jarvis_local",
            "action": "remember",
        }

    if kind == "inbox":
        return {
            "ok": True,
            "reply": "JARVIS inbox report:\n\n" + format_inbox_report(30),
            "engine": "jarvis_local",
            "action": "inbox",
        }

    if kind == "open":
        row = _find_inquiry(intent.get("id") or "")
        if not row:
            return {
                "ok": True,
                "reply": f"JARVIS: no inquiry matching {intent.get('id')}. Try: show inbox",
                "engine": "jarvis_local",
                "action": "open",
            }
        return {
            "ok": True,
            "reply": format_inquiry_detail(row),
            "engine": "jarvis_local",
            "action": "open",
            "inquiry": row,
        }

    if kind == "briefing":
        from services.creator_jarvis import systems_scan

        return {
            "ok": True,
            "reply": systems_scan(),
            "engine": "jarvis_local",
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
                "reply": f"JARVIS: send failed — {result.get('error')}",
                "engine": "jarvis_local",
                "action": "send_error",
            }
        preview = result.get("preview") or ""
        return {
            "ok": True,
            "reply": (
                f"JARVIS: message dispatched to {result.get('to')} "
                f"(via {result.get('delivery') or 'email'}), boss.\n\nPreview:\n{preview}"
            ),
            "engine": "jarvis_local",
            "action": "send",
            "mail": result,
        }

    return None
