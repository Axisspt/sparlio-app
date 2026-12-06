"""
Creator Ops API — gated by logged-in CREATOR_EMAILS session (no ADMIN_TOKEN).
High-end private agent + inquiry inbox + pulse. Public customer app unchanged.
"""
from __future__ import annotations

import json
import logging
import re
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

_STATUS_KIND = "creator_status"


def require_creator(user: Dict[str, Any] = Depends(require_user)) -> Dict[str, Any]:
    email = (user.get("email") or "").strip().lower()
    if not is_creator_email(email):
        raise HTTPException(403, "Creator access only.")
    return user


class AiIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    history: List[Dict[str, str]] = Field(default_factory=list)
    remember: bool = False


class ReplyIn(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)
    subject: str = ""
    send_email: bool = True


class StatusIn(BaseModel):
    status: str = Field(..., description="new|reading|replied|done|later")


class TrainIn(BaseModel):
    note: str = Field(..., min_length=2, max_length=500)
    weight: float = 1.0


def _status_map() -> Dict[str, str]:
    out: Dict[str, str] = {}
    for log in admin_store.list_logs(300, kind=_STATUS_KIND):
        meta = log.get("meta") or {}
        iid = str(meta.get("item_id") or "")
        st = str(meta.get("status") or "")
        if iid and st:
            out[iid] = st
    return out


def _inbox_items(limit: int = 80, kind: str = "", status: str = "") -> List[Dict[str, Any]]:
    statuses = _status_map()
    rows = admin_store.list_feedback(max(limit, 120))
    out: List[Dict[str, Any]] = []
    for r in rows:
        meta = dict(r.get("meta") or {})
        k = str(meta.get("kind") or "feedback")
        if kind and k != kind:
            continue
        iid = str(r.get("id"))
        st = statuses.get(iid) or "new"
        if status and st != status:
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
                "status": st,
                "meta": meta,
            }
        )
    for log in admin_store.list_logs(limit, kind="creator_out"):
        meta = log.get("meta") or {}
        if kind and str(meta.get("inquiry_kind") or "") != kind and kind:
            continue
        out.append(
            {
                "id": f"out-{log.get('id')}",
                "created_at": log.get("created_at"),
                "rating": None,
                "message": log.get("message"),
                "page": meta.get("page") or "",
                "page_url": meta.get("page_url") or "",
                "kind": meta.get("inquiry_kind") or "reply",
                "user_email": meta.get("to_email") or "",
                "direction": "out",
                "status": "replied",
                "in_reply_to": meta.get("in_reply_to"),
                "meta": meta,
            }
        )
    out.sort(key=lambda x: float(x.get("created_at") or 0), reverse=True)
    return out[:limit]


def _briefing_context() -> str:
    items = _inbox_items(40)
    inbound = [i for i in items if i.get("direction") == "in"]
    bugs = [i for i in inbound if i.get("kind") == "bug" and i.get("status") != "done"]
    ideas = [i for i in inbound if i.get("kind") == "idea" and i.get("status") != "done"]
    other = [i for i in inbound if i.get("kind") not in ("bug", "idea") and i.get("status") != "done"]
    lines = [
        f"Open items: {len(bugs)} bugs, {len(ideas)} ideas, {len(other)} other/help.",
        "Prioritize bugs first, then high-star ideas, then help queries.",
        "Recent inbound (id | kind | status | stars | page | from | text):",
    ]
    for i in inbound[:16]:
        lines.append(
            f"- #{i.get('id')} [{i.get('kind')}|{i.get('status')}] ★{i.get('rating') or '-'} "
            f"page={i.get('page')} from={i.get('user_email') or 'anon'}: {(i.get('message') or '')[:160]}"
        )
    try:
        import ai_manager

        radar = ai_manager.radar_summary()
        lines.append("AI radar: " + json.dumps(radar.get("providers") or radar, ensure_ascii=False)[:700])
    except Exception:
        pass
    try:
        from services.persona_memory import persona_memory

        mem = persona_memory.notes_for_prompt(creator_mode=True, limit=8)
        if mem:
            lines.append("Creator training notes:\n" + mem)
    except Exception:
        pass
    return "\n".join(lines)


def _local_agent_reply(msg: str, ctx: str) -> str:
    low = msg.lower()
    if any(k in low for k in ("report", "brief", "zusammenfass", "summary", "lage", "status")):
        return (
            "## Creator Ops Report\n"
            + ctx[:1800]
            + "\n\n**Ask:** Soll ich die Top-Bugs zuerst angehen, Ideas parken, oder eine Nutzer-Antwort entwerfen?"
        )
    if "bug" in low:
        bugs = [ln for ln in ctx.splitlines() if "[bug|" in ln.lower() or "[bug]" in ln.lower()]
        body = "\n".join(bugs[:8]) or "Keine offenen Bugs in der Inbox-Fensterung."
        return f"## Bug triage\n{body}\n\n**Ask:** Welche Bug-ID soll ich als done markieren oder eine Antwort drauf entwerfen?"
    return (
        "Ich bin dein Creator Ops Agent. Ich kann Inbox zusammenfassen, priorisieren, "
        "Ja/Nein empfehlen und Antworten entwerfen.\n\n"
        f"Kurzkontext:\n{ctx[:900]}\n\n**Ask:** Was soll ich als Nächstes tun — Report, Bug-Triage, oder Reply-Entwurf?"
    )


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
    items = _inbox_items(120)
    inbound = [i for i in items if i.get("direction") == "in"]
    by_kind: Dict[str, int] = {}
    by_status: Dict[str, int] = {}
    for i in inbound:
        k = str(i.get("kind") or "feedback")
        by_kind[k] = by_kind.get(k, 0) + 1
        st = str(i.get("status") or "new")
        by_status[st] = by_status.get(st, 0) + 1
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
        "by_status": by_status,
        "ai_radar": radar,
        "open_bugs": by_kind.get("bug", 0),
        "open_ideas": by_kind.get("idea", 0),
    }


@router.get("/briefing")
async def creator_briefing(user: Dict[str, Any] = Depends(require_creator)):
    """Auto report the agent would open with — no chat required."""
    ctx = _briefing_context()
    items = _inbox_items(40)
    inbound = [i for i in items if i.get("direction") == "in" and i.get("status") != "done"]
    top = inbound[:5]
    decisions = []
    for i in top:
        kind = i.get("kind")
        if kind == "bug":
            decisions.append(
                {
                    "id": i.get("id"),
                    "ask": f"Bug #{i.get('id')}: sofort fixen?",
                    "options": ["yes_fix", "later", "need_info"],
                }
            )
        elif kind == "idea":
            decisions.append(
                {
                    "id": i.get("id"),
                    "ask": f"Idee #{i.get('id')}: in Roadmap?",
                    "options": ["yes_ship", "later", "no"],
                }
            )
    report = (
        f"Boss, hier ist dein Ops-Report.\n\n{ctx[:1600]}\n\n"
        f"Offene Vorgänge: {len(inbound)}. Ich empfehle zuerst Bugs, dann Ideen.\n"
        "Sag mir: Report vertiefen, Bug-Triage, oder Reply entwerfen?"
    )
    return {"ok": True, "report": report, "decisions": decisions[:4], "open": len(inbound)}


@router.get("/inbox")
async def creator_inbox(
    kind: str = "",
    status: str = "",
    limit: int = 80,
    user: Dict[str, Any] = Depends(require_creator),
):
    limit = max(1, min(200, int(limit or 80)))
    kind = (kind or "").strip().lower()
    status = (status or "").strip().lower()
    if kind in ("all", "*"):
        kind = ""
    if status in ("all", "*"):
        status = ""
    return {"ok": True, "items": _inbox_items(limit, kind, status)}


@router.post("/inbox/{item_id}/status")
async def creator_set_status(
    item_id: str,
    body: StatusIn,
    user: Dict[str, Any] = Depends(require_creator),
):
    st = (body.status or "").strip().lower()
    if st not in ("new", "reading", "replied", "done", "later"):
        raise HTTPException(400, "Invalid status.")
    found = any(str(i.get("id")) == str(item_id) and i.get("direction") == "in" for i in _inbox_items(200))
    if not found:
        raise HTTPException(404, "Inquiry not found.")
    admin_store.add_log(
        message=f"status:{st}",
        level="info",
        kind=_STATUS_KIND,
        meta={"item_id": str(item_id), "status": st, "by": user.get("email"), "at": time.time()},
    )
    return {"ok": True, "id": item_id, "status": st}


@router.post("/inbox/{item_id}/reply")
async def creator_reply(
    item_id: str,
    body: ReplyIn,
    user: Dict[str, Any] = Depends(require_creator),
):
    target = None
    for i in _inbox_items(200):
        if str(i.get("id")) == str(item_id) and i.get("direction") == "in":
            target = i
            break
    if not target:
        raise HTTPException(404, "Inquiry not found.")

    to_email = (target.get("user_email") or "").strip()
    emailed = False
    if body.send_email and to_email and "@" in to_email:
        subject = (body.subject or "").strip() or f"Re: Sparlio ({target.get('kind') or 'feedback'})"
        html = (
            f"<div style='font-family:system-ui,sans-serif;color:#163020'>"
            f"<p>Hallo,</p><p>{body.body}</p>"
            f"<p style='color:#64748b;font-size:13px'>— sparlio. Creator Ops</p></div>"
        )
        try:
            await send_email(to_email, subject, html, body.body)
            emailed = True
        except Exception as exc:
            logger.warning("creator reply email failed: %s", exc)
            raise HTTPException(502, "Email send failed.") from exc
    elif body.send_email and not to_email:
        # Store outbound note even without email — still useful for ops trail
        emailed = False

    admin_store.add_log(
        message=body.body[:4000],
        level="info",
        kind="creator_out",
        meta={
            "to_email": to_email,
            "subject": (body.subject or "").strip(),
            "in_reply_to": target.get("id"),
            "inquiry_kind": target.get("kind"),
            "page": target.get("page"),
            "page_url": target.get("page_url"),
            "from_creator": user.get("email"),
            "emailed": emailed,
            "reply_id": "cr_" + uuid.uuid4().hex[:12],
            "created_at": time.time(),
        },
    )
    admin_store.add_log(
        message="status:replied",
        level="info",
        kind=_STATUS_KIND,
        meta={"item_id": str(item_id), "status": "replied", "by": user.get("email"), "at": time.time()},
    )
    return {"ok": True, "to": to_email or None, "emailed": emailed}


@router.post("/inbox/{item_id}/draft-reply")
async def creator_draft_reply(item_id: str, user: Dict[str, Any] = Depends(require_creator)):
    target = None
    for i in _inbox_items(200):
        if str(i.get("id")) == str(item_id) and i.get("direction") == "in":
            target = i
            break
    if not target:
        raise HTTPException(404, "Inquiry not found.")
    prompt = (
        "Draft a short, friendly German reply from Sparlio Creator Ops to this user inquiry. "
        "No fluff. Offer next step if useful.\n"
        f"kind={target.get('kind')} page={target.get('page')} stars={target.get('rating')}\n"
        f"message={target.get('message')}"
    )
    draft = ""
    engine = "fallback"
    try:
        from services.gemini_chat import generate_chat_reply

        draft, engine = await generate_chat_reply(
            message=prompt,
            history=[],
            lang="de",
            mode="help",
            context={"creator_mode": True, "assistant": "ops"},
        )
    except Exception:
        draft = ""
        engine = "error"

    unreachable = bool(
        re.search(r"nicht erreichbar|not available|verbindungsst[oö]rung|try again", draft or "", re.I)
    )
    if (engine or "").lower() == "error" or not (draft or "").strip() or unreachable:
        draft = (
            f"Danke für dein Feedback zu Sparlio ({target.get('kind')}). "
            f"Wir haben deine Nachricht erhalten und schauen uns das an. "
            f"Falls du mehr Details hast, antworte einfach auf diese Mail."
        )
        engine = "template"
    return {"ok": True, "draft": (draft or "").strip(), "engine": engine, "item": target}


@router.post("/train")
async def creator_train(body: TrainIn, user: Dict[str, Any] = Depends(require_creator)):
    """Store a creator preference note the agent will reuse (not ML training)."""
    try:
        from services.persona_memory import persona_memory

        persona_memory.remember(
            body.note,
            audience="creator",
            weight=float(body.weight or 1.0),
            meta={"by": user.get("email"), "source": "creator_ops"},
        )
    except Exception as exc:
        raise HTTPException(500, "Could not store training note.") from exc
    admin_store.add_log(
        message=body.note[:500],
        level="info",
        kind="creator_train",
        meta={"by": user.get("email"), "at": time.time()},
    )
    return {"ok": True, "stored": True}


@router.post("/ai")
async def creator_ai(body: AiIn, user: Dict[str, Any] = Depends(require_creator)):
    msg = (body.message or "").strip()
    ctx_block = _briefing_context()

    # Optional: learn from explicit boss instructions
    if body.remember or re.search(r"\b(remember|merke|merk dir|note that|notiere)\b", msg, re.I):
        try:
            from services.persona_memory import persona_memory

            persona_memory.remember(
                msg[:500],
                audience="creator",
                weight=1.2,
                meta={"by": user.get("email"), "source": "creator_ai"},
            )
        except Exception:
            pass

    history = []
    for h in (body.history or [])[-14:]:
        if not isinstance(h, dict):
            continue
        role = (h.get("role") or "user").strip().lower()
        content = (h.get("content") or h.get("text") or "").strip()
        if content and role in ("user", "assistant", "model"):
            history.append({"role": "user" if role == "user" else "model", "content": content})

    prompt = (
        "You are Sparlio Creator Ops Agent — a private executive aide for the app creator only. "
        "You are MORE capable and candid than the public Help AI. "
        "Your job: manage inbox (bug/idea/other/help), write reports, propose clear decisions, "
        "ask the boss what to do next, draft user replies, and remember preferences when told. "
        "Always end with one short **Ask:** question for the boss when a decision is needed. "
        "Structure answers with short headings. Use German unless the boss writes English.\n\n"
        f"LIVE OPS CONTEXT:\n{ctx_block}\n\nBOSS:\n{msg}"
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
        reply = ""
        engine = "error"

    unreachable = bool(
        re.search(r"nicht erreichbar|not available|verbindungsst[oö]rung|try again", reply or "", re.I)
    )
    if (engine or "").lower() == "error" or not (reply or "").strip() or unreachable:
        reply = _local_agent_reply(msg, ctx_block)
        engine = "local_agent"

    # Extract simple decision chips from reply
    decisions: List[Dict[str, str]] = []
    if re.search(r"\*\*Ask:\*\*|Ask:", reply or "", re.I):
        decisions = [
            {"id": "yes", "label": "Ja / machen"},
            {"id": "later", "label": "Später"},
            {"id": "no", "label": "Nein"},
            {"id": "more", "label": "Mehr Details"},
        ]

    return {
        "ok": True,
        "reply": reply,
        "engine": engine,
        "assistant": "creator_ops_agent",
        "decisions": decisions,
    }
