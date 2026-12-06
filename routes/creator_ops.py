"""
Creator Ops API — gated by logged-in CREATOR_EMAILS session (no ADMIN_TOKEN).
AI desk + inquiry inbox + light pulse. Public customer app unchanged.
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth_api import require_user, send_email
from services.admin_store import admin_store
from services.persona import is_creator_email

logger = logging.getLogger("sparlio.creator_ops")

router = APIRouter(prefix="/api/creator-ops", tags=["creator-ops"])


def require_creator(user: Dict[str, Any] = Depends(require_user)) -> Dict[str, Any]:
    email = (user.get("email") or "").strip().lower()
    if not is_creator_email(email):
        raise HTTPException(403, "Creator access only.")
    return user


class AiIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    history: List[Dict[str, str]] = Field(default_factory=list)


class ReplyIn(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)
    subject: str = ""


def _inbox_items(limit: int = 80, kind: str = "") -> List[Dict[str, Any]]:
    rows = admin_store.list_feedback(limit)
    out: List[Dict[str, Any]] = []
    for r in rows:
        meta = r.get("meta") or {}
        k = str(meta.get("kind") or "feedback")
        if kind and k != kind:
            continue
        out.append(
            {
                "id": r.get("id"),
                "created_at": r.get("created_at"),
                "rating": r.get("rating"),
                "message": r.get("message"),
                "page": r.get("page"),
                "page_url": meta.get("page_url") or r.get("page") or "",
                "kind": k,
                "user_email": meta.get("user_email") or "",
                "direction": "in",
                "meta": meta,
            }
        )
    # Outgoing replies (stored as logs)
    for log in admin_store.list_logs(limit, kind="creator_out"):
        meta = log.get("meta") or {}
        if kind and str(meta.get("kind") or "") not in ("", kind):
            # still show outs tagged with same inquiry kind when filtering
            if str(meta.get("inquiry_kind") or "") != kind:
                continue
        out.append(
            {
                "id": f"out-{log.get('id')}",
                "created_at": log.get("created_at"),
                "rating": None,
                "message": log.get("message"),
                "page": meta.get("page") or "",
                "page_url": meta.get("page_url") or "",
                "kind": meta.get("inquiry_kind") or meta.get("kind") or "reply",
                "user_email": meta.get("to_email") or "",
                "direction": "out",
                "in_reply_to": meta.get("in_reply_to"),
                "meta": meta,
            }
        )
    out.sort(key=lambda x: float(x.get("created_at") or 0), reverse=True)
    return out[:limit]


def _briefing_context() -> str:
    items = _inbox_items(30)
    bugs = sum(1 for i in items if i.get("kind") == "bug" and i.get("direction") == "in")
    ideas = sum(1 for i in items if i.get("kind") == "idea" and i.get("direction") == "in")
    other = sum(1 for i in items if i.get("kind") == "other" and i.get("direction") == "in")
    lines = [
        f"Inbox pulse: {bugs} bugs, {ideas} ideas, {other} other (recent window).",
        "Recent inbound:",
    ]
    for i in items:
        if i.get("direction") != "in":
            continue
        lines.append(
            f"- [{i.get('kind')}] stars={i.get('rating')} page={i.get('page')} "
            f"from={i.get('user_email') or 'anon'}: {(i.get('message') or '')[:180]}"
        )
        if len(lines) > 18:
            break
    try:
        import ai_manager

        radar = ai_manager.radar_summary()
        lines.append("AI radar: " + json.dumps(radar.get("providers") or radar, ensure_ascii=False)[:800])
    except Exception:
        pass
    return "\n".join(lines)


@router.get("/me")
async def creator_me(user: Dict[str, Any] = Depends(require_creator)):
    return {
        "ok": True,
        "email": user.get("email"),
        "name": user.get("name"),
        "is_creator": True,
    }


@router.get("/pulse")
async def creator_pulse(user: Dict[str, Any] = Depends(require_creator)):
    stats = admin_store.stats()
    items = _inbox_items(100)
    inbound = [i for i in items if i.get("direction") == "in"]
    by_kind: Dict[str, int] = {}
    for i in inbound:
        k = str(i.get("kind") or "feedback")
        by_kind[k] = by_kind.get(k, 0) + 1
    radar = {}
    try:
        import ai_manager

        radar = ai_manager.radar_summary()
    except Exception:
        radar = {}
    return {
        "ok": True,
        "store": stats,
        "inbox_total": len(inbound),
        "by_kind": by_kind,
        "ai_radar": radar,
    }


@router.get("/inbox")
async def creator_inbox(
    kind: str = "",
    limit: int = 80,
    user: Dict[str, Any] = Depends(require_creator),
):
    limit = max(1, min(200, int(limit or 80)))
    kind = (kind or "").strip().lower()
    if kind in ("all", "*"):
        kind = ""
    return {"ok": True, "items": _inbox_items(limit, kind)}


@router.post("/inbox/{item_id}/reply")
async def creator_reply(
    item_id: str,
    body: ReplyIn,
    user: Dict[str, Any] = Depends(require_creator),
):
    # Find inbound item
    target = None
    for i in _inbox_items(200):
        if str(i.get("id")) == str(item_id) and i.get("direction") == "in":
            target = i
            break
    if not target:
        raise HTTPException(404, "Inquiry not found.")
    to_email = (target.get("user_email") or "").strip()
    if not to_email or "@" not in to_email:
        raise HTTPException(400, "No user email on this inquiry — cannot send reply.")

    subject = (body.subject or "").strip() or f"Re: Sparlio ({target.get('kind') or 'feedback'})"
    html = (
        f"<div style='font-family:system-ui,sans-serif;color:#163020'>"
        f"<p>Hallo,</p>"
        f"<p>{body.body}</p>"
        f"<p style='color:#64748b;font-size:13px'>— sparlio. Creator Ops</p>"
        f"</div>"
    )
    try:
        await send_email(to_email, subject, html, body.body)
    except Exception as exc:
        logger.warning("creator reply email failed: %s", exc)
        raise HTTPException(502, "Email send failed.") from exc

    admin_store.add_log(
        message=body.body[:4000],
        level="info",
        kind="creator_out",
        meta={
            "to_email": to_email,
            "subject": subject,
            "in_reply_to": target.get("id"),
            "inquiry_kind": target.get("kind"),
            "page": target.get("page"),
            "page_url": target.get("page_url"),
            "from_creator": user.get("email"),
            "reply_id": "cr_" + uuid.uuid4().hex[:12],
            "created_at": time.time(),
        },
    )
    return {"ok": True, "to": to_email, "subject": subject}


@router.post("/ai")
async def creator_ai(body: AiIn, user: Dict[str, Any] = Depends(require_creator)):
    msg = (body.message or "").strip()
    ctx_block = _briefing_context()
    history = []
    for h in (body.history or [])[-12]:
        role = (h.get("role") or "user").strip().lower()
        content = (h.get("content") or h.get("text") or "").strip()
        if content and role in ("user", "assistant", "model"):
            history.append({"role": "user" if role == "user" else "model", "content": content})

    prompt = (
        "You are Sparlio Creator Ops AI — private co-pilot for the creator/boss only. "
        "Summarize inbox, prioritize bugs/ideas, suggest clear yes/no decisions. Be concise.\n\n"
        f"INBOX CONTEXT:\n{ctx_block}\n\nBOSS ASKS:\n{msg}"
    )

    reply = ""
    engine = "fallback"
    try:
        from services.gemini_chat import generate_chat_reply

        reply, engine = await generate_chat_reply(
            message=prompt,
            history=history,
            lang="de",
            mode="help",
            context={"creator_mode": True, "assistant": "ops"},
        )
    except Exception as exc:
        logger.warning("creator ai failed: %s", exc)
        reply = (
            "Kurz-Briefing (ohne Live-AI):\n" + ctx_block[:1200]
            if "zusammenfass" in msg.lower() or "summary" in msg.lower() or "brief" in msg.lower()
            else "AI gerade nicht erreichbar. Inbox-Kontext liegt vor — bitte später nochmal oder nutze Pulse/Inbox."
        )
        engine = "local_fallback"

    return {
        "ok": True,
        "reply": reply,
        "engine": engine,
        "assistant": "creator_ops",
    }
