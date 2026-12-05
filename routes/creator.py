"""
Creator cockpit APIs — only for verified creator login (CREATOR_EMAILS / CREATOR_TOKEN env).
Funnel: inquiries, dual-assistant briefing, boss commands, email replies to users.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from auth_api import require_user
from services.persona import (
    is_creator_request,
    resolve_assistant_lane,
    who_am_i_reply,
)

logger = logging.getLogger("sparlio.creator")

router = APIRouter(prefix="/api/creator", tags=["creator"], include_in_schema=False)


def require_creator(
    user: Dict[str, Any] = Depends(require_user),
    x_sparlio_creator_token: Optional[str] = Header(None, alias="X-Sparlio-Creator-Token"),
) -> Dict[str, Any]:
    if not is_creator_request(
        header_token=x_sparlio_creator_token,
        user_email=user.get("email"),
    ):
        raise HTTPException(status_code=403, detail="Creator access only.")
    return user


class CommandIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    assistant: str = "both"  # ops | product | both
    lang: str = "de"
    history: Optional[List[Dict[str, str]]] = None


class NoteIn(BaseModel):
    note: str = Field(..., min_length=1, max_length=2000)
    tag: str = "preference"


class InquiryReplyIn(BaseModel):
    message: str = Field(..., min_length=2, max_length=4000)
    subject: str = ""


@router.get("/status")
async def creator_status(user: Dict[str, Any] = Depends(require_creator)):
    from knowledge.creator_jarvis import CAPABILITIES, JARVIS_FULL, JARVIS_NAME

    return {
        "ok": True,
        "is_creator": True,
        "name": user.get("name"),
        "jarvis": {"name": JARVIS_NAME, "full": JARVIS_FULL},
        "assistants": [
            {"id": "jarvis", "name": JARVIS_NAME, "role": "creator_companion"},
            {"id": "ops", "name": "Sparlio Ops", "role": "operations"},
            {"id": "product", "name": "Sparlio Product", "role": "experience"},
            {"id": "support", "name": "Support Desk", "role": "inquiries"},
        ],
        "capabilities": CAPABILITIES,
        "boss_protocol": True,
        "ultimate_access": True,
    }


@router.get("/systems")
async def creator_systems(user: Dict[str, Any] = Depends(require_creator)):
    from services.creator_jarvis import systems_scan

    return {"ok": True, "report": systems_scan()}


@router.get("/briefing")
async def creator_briefing(user: Dict[str, Any] = Depends(require_creator)):
    """Dual assistant status report built from live health + feedback + logs."""
    ops: Dict[str, Any] = {"assistant": "ops", "status": "green", "lines": []}
    product: Dict[str, Any] = {"assistant": "product", "status": "green", "lines": []}

    # --- Ops pulse ---
    try:
        import ai_manager

        slots = ai_manager.configured_slots()
        active = [k for k, v in slots.items() if v]
        if not active:
            ops["status"] = "red"
            ops["lines"].append("No AI provider keys configured — chat will degrade.")
        else:
            ops["lines"].append(f"AI slots live: {', '.join(active)}")
            ops["status"] = "green"
    except Exception as exc:
        ops["status"] = "yellow"
        ops["lines"].append(f"AI slot check failed: {str(exc)[:120]}")

    try:
        from services.edge_metrics import metrics

        snap = metrics.snapshot() if hasattr(metrics, "snapshot") else {}
        if isinstance(snap, dict):
            chats = int(snap.get("chat_total") or 0)
            fails = int(snap.get("chat_errors") or 0)
            rl = int(snap.get("chat_rate_limited") or 0)
            ops["lines"].append(f"Chat metrics: total≈{chats}, fails≈{fails}, rate_limited≈{rl}")
            if fails and chats and fails / max(chats, 1) > 0.25:
                ops["status"] = "yellow" if ops["status"] == "green" else ops["status"]
                ops["lines"].append("Elevated chat failure ratio — check provider cooldowns.")
    except Exception:
        pass

    try:
        from services.admin_store import admin_store

        logs = admin_store.list_logs(12)
        err_logs = [x for x in logs if (x.get("level") or "").lower() in ("error", "warn", "warning")]
        if err_logs:
            if ops["status"] == "green":
                ops["status"] = "yellow"
            ops["lines"].append(f"Recent warn/error logs: {len(err_logs)} (see inbox)")
            for row in err_logs[:3]:
                ops["lines"].append(f"• [{row.get('kind')}] {str(row.get('message') or '')[:140]}")
        else:
            ops["lines"].append("No recent warn/error logs in admin store.")
    except Exception as exc:
        ops["lines"].append(f"Log read skipped: {str(exc)[:100]}")

    ops["recommend"] = (
        "Keep at least two AI keys warm; skim /api/creator/inbox for red logs."
        if ops["status"] != "green"
        else "Ops stable — optional: rotate a spare GEMINI/GROQ key into the pool."
    )

    # --- Product pulse ---
    try:
        from services.admin_store import admin_store

        fb = admin_store.list_feedback(20)
        product["lines"].append(f"Feedback inbox: {len(fb)} recent items")
        if not fb:
            product["status"] = "yellow"
            product["lines"].append("No tester feedback yet — ask testers to use the FAB.")
        else:
            themes: Dict[str, int] = {}
            for row in fb:
                kind = str((row.get("meta") or {}).get("kind") or "feedback")
                themes[kind] = themes.get(kind, 0) + 1
                msg = str(row.get("message") or "").strip()
                if msg:
                    product["lines"].append(
                        f"• ★{row.get('rating') or '–'} [{kind}] {msg[:120]}"
                    )
            top = sorted(themes.items(), key=lambda kv: -kv[1])[:4]
            product["lines"].insert(1, "Themes: " + ", ".join(f"{k}×{v}" for k, v in top))
            low = [r for r in fb if isinstance(r.get("rating"), int) and r["rating"] <= 2]
            if low:
                product["status"] = "yellow"
                product["lines"].append(f"{len(low)} low-star notes — prioritize those first.")
    except Exception as exc:
        product["status"] = "yellow"
        product["lines"].append(f"Feedback read failed: {str(exc)[:120]}")

    product["recommend"] = (
        "Ship: (1) Liste→Märkte friction, (2) Rezept speed feel, (3) close top feedback themes."
    )

    joint = (
        f"Boss briefing — Ops {ops['status'].upper()}, Product {product['status'].upper()}. "
        f"Ops: {ops['lines'][0] if ops['lines'] else 'n/a'} | "
        f"Product: {product['lines'][0] if product['lines'] else 'n/a'}"
    )

    return {
        "ok": True,
        "generated_at": time.time(),
        "boss": {"name": user.get("name")},
        "joint": joint,
        "ops": ops,
        "product": product,
        "who": who_am_i_reply(creator_mode=True, lang="en"),
    }


@router.get("/inbox")
async def creator_inbox(
    user: Dict[str, Any] = Depends(require_creator),
    limit: int = 40,
):
    """All tester feedback + recent logs funnel to the creator."""
    limit = max(1, min(int(limit or 40), 100))
    feedback: List[Dict[str, Any]] = []
    logs: List[Dict[str, Any]] = []
    try:
        from services.admin_store import admin_store

        feedback = admin_store.list_feedback(limit)
        logs = admin_store.list_logs(limit)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Inbox unavailable: {exc}") from exc

    def _scrub(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        out = []
        for it in items:
            row = dict(it)
            msg = str(row.get("message") or "")
            for needle in ("AIza", "sk-", "Bearer "):
                if needle in msg:
                    row["message"] = "[redacted]"
                    break
            out.append(row)
        return out

    return {
        "ok": True,
        "feedback": _scrub(feedback),
        "logs": _scrub(logs),
        "counts": {"feedback": len(feedback), "logs": len(logs)},
    }


@router.get("/inquiries")
async def creator_inquiries(
    user: Dict[str, Any] = Depends(require_creator),
    limit: int = 60,
):
    """Ultimate inquiry feed: contact, ratings, suggestions, exit surveys."""
    from services.creator_inquiries import unified_inquiries

    items = unified_inquiries(max(1, min(int(limit or 60), 150)))
    open_n = sum(1 for x in items if (x.get("status") or "open") == "open")
    return {
        "ok": True,
        "items": items,
        "counts": {"total": len(items), "open": open_n},
    }


@router.post("/inquiries/{inquiry_id}/reply")
async def creator_inquiry_reply(
    inquiry_id: str,
    body: InquiryReplyIn,
    user: Dict[str, Any] = Depends(require_creator),
):
    """Reply to a user inquiry — email lands on their contact address."""
    from services.creator_inquiries import reply_to_inquiry, store_outbound_reply_note

    try:
        result = await reply_to_inquiry(
            inquiry_id,
            reply_text=body.message,
            subject=body.subject or "",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("inquiry reply failed: %s", exc)
        raise HTTPException(status_code=500, detail="Reply delivery failed.") from exc

    store_outbound_reply_note(
        result.get("id") or inquiry_id,
        result.get("to") or "",
        body.message,
    )
    return result


@router.post("/command")
async def creator_command(
    body: CommandIn,
    user: Dict[str, Any] = Depends(require_creator),
):
    """
    Dedicated creator agent.
    1) Programmed intents (inbox / send email / report) — no AI API needed
    2) Optional AI for free-form chat when keys exist
    """
    import ai_manager
    from services.creator_agent import handle_local
    from services.persona import enrich_context_for_persona, match_persona_fast
    from services.persona_memory import persona_memory

    msg = (body.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Empty command.")
    lang = (body.lang or "de").strip().lower()[:2]
    lane = resolve_assistant_lane(msg, body.assistant)

    # --- Programmed desk first (Gmail send / inbox / report) ---
    try:
        local = await handle_local(msg, lang=lang)
    except Exception as exc:
        logger.exception("creator local agent failed: %s", exc)
        local = None
    if local and local.get("reply"):
        return {
            "ok": True,
            "reply": local["reply"],
            "engine": local.get("engine") or "creator_local",
            "action": local.get("action"),
            "mail": local.get("mail"),
            "assistant": "support",
            "creator_mode": True,
            "persona": "creator_desk",
            "ai_required": False,
        }

    fast = match_persona_fast(msg, creator_mode=True, lang=lang, mode="help")
    if fast:
        reply, engine = fast
        return {
            "ok": True,
            "reply": reply,
            "engine": engine,
            "assistant": lane,
            "creator_mode": True,
            "persona": "sparlio",
        }

    ctx = enrich_context_for_persona(
        {"assistant": lane, "creator_command": True},
        creator_mode=True,
    )
    try:
        from knowledge.creator_jarvis import JARVIS_VOICE
        from services.creator_inquiries import inquiries_prompt_digest

        ctx["inquiries_digest"] = inquiries_prompt_digest(18)
        ctx["jarvis_voice"] = JARVIS_VOICE
    except Exception:
        ctx["inquiries_digest"] = ""

    prefixed = msg
    if lane == "ops" and "@ops" not in msg.lower():
        prefixed = f"@ops {msg}"
    elif lane == "product" and "@product" not in msg.lower():
        prefixed = f"@product {msg}"

    ctx["assistant_lane"] = lane
    jarvis_prefix = ""
    try:
        from knowledge.creator_jarvis import JARVIS_VOICE

        jarvis_prefix = JARVIS_VOICE + "\n\n"
    except Exception:
        pass
    if ctx.get("inquiries_digest"):
        prefixed = (
            jarvis_prefix
            + "[Creator inquiry feed — who sent what]\n"
            + ctx["inquiries_digest"]
            + "\n\n[Boss command]\n"
            + prefixed
        )
    elif jarvis_prefix:
        prefixed = jarvis_prefix + prefixed

    history = list(body.history or [])[-12:]
    try:
        reply, engine = await ai_manager.generate_reply(
            prefixed,
            history=history,
            lang=lang,
            mode="help",
            context=ctx,
            speed_first=True,
        )
    except Exception as exc:
        logger.exception("creator command failed: %s", exc)
        reply, engine = ("", "error")

    if engine in ("error", "unconfigured") or not (reply or "").strip():
        from services.creator_agent import format_inbox_report
        from services.creator_jarvis import list_capabilities

        reply = (
            "JARVIS: AI uplink offline — local systems still online, boss.\n\n"
            + format_inbox_report(12)
            + "\n\n"
            + list_capabilities()
        )
        engine = "jarvis_local_fallback"

    # Light memory: store short boss preferences when they say remember/merke
    low = msg.lower()
    if any(k in low for k in ("remember", "merke", "merk dir", "note that", "notiere")):
        try:
            persona_memory.remember(
                msg[:500],
                audience="creator",
                weight=1.2,
                meta={"tag": "boss_command"},
            )
        except Exception:
            pass

    return {
        "ok": True,
        "reply": reply,
        "engine": engine,
        "assistant": lane,
        "creator_mode": True,
        "persona": "sparlio",
        "ai_required": not str(engine or "").startswith(("jarvis", "creator_local", "persona")),
    }


@router.post("/note")
async def creator_note(body: NoteIn, user: Dict[str, Any] = Depends(require_creator)):
    from services.persona_memory import persona_memory

    persona_memory.remember(
        body.note.strip()[:500],
        audience="creator",
        weight=1.0,
        meta={"tag": (body.tag or "preference")[:40], "email": user.get("email")},
    )
    return {"ok": True, "stored": True}


@router.get("/notes")
async def creator_notes(user: Dict[str, Any] = Depends(require_creator), limit: int = 30):
    from services.persona_memory import persona_memory

    items = persona_memory.list_notes(limit=max(1, min(limit, 100)))
    creator_only = [x for x in items if (x.get("audience") or "") in ("creator", "all")]
    return {"ok": True, "items": creator_only}
