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

from auth_api import optional_user, require_user, send_email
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
    agent: str = Field(default="nova", description="nova|sam|mira|lex")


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


def _open_inquiry_jobs(limit: int = 20) -> List[Dict[str, Any]]:
    """Live user chat/inquiry jobs for the staff floor."""
    from auth_api import db_exec

    try:
        rows = (
            db_exec(
                "SELECT * FROM support_tickets WHERE COALESCE(status,'open') IN ('open','pending') "
                "ORDER BY pinned DESC, priority ASC, updated_at DESC LIMIT ?",
                (int(limit),),
                fetch="all",
            )
            or []
        )
    except Exception:
        rows = []
    out: List[Dict[str, Any]] = []
    for r in rows:
        out.append(
            {
                "id": r.get("id"),
                "email": r.get("email") or "",
                "name": r.get("display_name") or r.get("name") or "",
                "preview": (r.get("preview") or r.get("message") or "")[:180],
                "priority": int(r.get("priority") or 3),
                "pinned": bool(r.get("pinned")),
                "assigned_agent": (r.get("assigned_agent") or "").strip().lower(),
                "unread_staff": int(r.get("unread_staff") or 0),
            }
        )
    return out


def _staff_workboard() -> Dict[str, Any]:
    from creator_cabin import creator_cabin

    jobs = _open_inquiry_jobs(24)
    items = _inbox_items(40)
    inbound = [i for i in items if i.get("direction") == "in"]
    bugs = [i for i in inbound if i.get("kind") == "bug" and i.get("status") != "done"]
    ideas = [i for i in inbound if i.get("kind") == "idea" and i.get("status") != "done"]
    other = [i for i in inbound if i.get("kind") not in ("bug", "idea") and i.get("status") != "done"]
    cabin_open = creator_cabin.list_tasks("open", 40)
    cabin_doing = creator_cabin.list_tasks("doing", 20)
    return {
        "open_chats": len(jobs),
        "jobs": jobs,
        "open_bugs": len(bugs),
        "open_ideas": len(ideas),
        "open_other": len(other),
        "cabin_open": len(cabin_open),
        "cabin_doing": len(cabin_doing),
        "cabin_tasks": cabin_open[:12],
        "idle": (
            len(jobs) == 0
            and len(bugs) == 0
            and len(other) == 0
            and len(cabin_open) == 0
            and len(cabin_doing) == 0
        ),
    }


def _briefing_context() -> str:
    board = _staff_workboard()
    items = _inbox_items(40)
    inbound = [i for i in items if i.get("direction") == "in"]
    lines = [
        "=== STAFF WORKBOARD ===",
        "Primary inputs: (1) Cabin boss work-list tasks (2) user chats/inquiries.",
        f"Cabin tasks open: {board.get('cabin_open', 0)} · doing: {board.get('cabin_doing', 0)}",
        f"Open chats: {board['open_chats']} · bugs: {board['open_bugs']} · ideas: {board['open_ideas']} · other/help: {board['open_other']}",
        "Idle floor: " + ("YES — be creative / funny / light personal desk-life if no jobs." if board["idle"] else "NO — work Cabin tasks + chats by age/priority."),
        "Cabin tasks (id | P | age | assignee | title):",
    ]
    for t in (board.get("cabin_tasks") or [])[:10]:
        lines.append(
            f"- cabin#{t.get('id')} P{t.get('priority')} age={t.get('age_label')} "
            f"@{t.get('assignee')}: {(t.get('title') or '')[:140]}"
        )
    if not board.get("cabin_tasks"):
        lines.append("- (no cabin tasks)")
    lines.append("Open chats (id | P | pin | agent | unread | from | preview):")
    for j in board["jobs"][:14]:
        lines.append(
            f"- chat#{j.get('id')} P{j.get('priority')} pin={int(bool(j.get('pinned')))} "
            f"agent={j.get('assigned_agent') or '-'} unread={j.get('unread_staff')} "
            f"from={j.get('email') or j.get('name') or 'anon'}: {j.get('preview')}"
        )
    if not board["jobs"]:
        lines.append("- (no open chats)")
    lines.append("Recent inbound feedback (id | kind | status | from | text):")
    for i in inbound[:12]:
        lines.append(
            f"- #{i.get('id')} [{i.get('kind')}|{i.get('status')}] "
            f"from={i.get('user_email') or 'anon'}: {(i.get('message') or '')[:140]}"
        )
    lines.append(
        "Teammate rules: hand off with **Handoff → Sam:** / **Handoff → Mira:** / **Handoff → Nova:**; "
        "optional **Leave:** if overloaded. User account data page = Control → Nutzer "
        "(old passwords never readable — Temp-Passwort / Reset-Code only)."
    )
    try:
        import ai_manager

        radar = ai_manager.radar_summary()
        lines.append("AI radar: " + json.dumps(radar.get("providers") or radar, ensure_ascii=False)[:500])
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


@router.get("/staff")
async def creator_staff_list(user: Dict[str, Any] = Depends(require_creator)):
    from creator_staff import list_staff

    return {"ok": True, "staff": list_staff(focus_only=True)}


@router.get("/staff/floor")
async def creator_staff_floor(user: Dict[str, Any] = Depends(require_creator)):
    """Live workboard for Auto-Run / human-style staffing."""
    from creator_cabin import creator_cabin

    board = _staff_workboard()
    cabin_open = creator_cabin.list_tasks("open", 40)
    cabin_doing = creator_cabin.list_tasks("doing", 20)
    idle = board["idle"] and not cabin_open and not cabin_doing
    return {
        "ok": True,
        "idle": idle,
        "open_chats": board["open_chats"],
        "open_bugs": board["open_bugs"],
        "open_ideas": board["open_ideas"],
        "open_other": board["open_other"],
        "cabin_open": len(cabin_open),
        "cabin_doing": len(cabin_doing),
        "cabin_tasks": cabin_open[:10],
        "jobs": board["jobs"][:12],
        "hint": (
            "Workboard empty — staff may be creative/funny."
            if idle
            else "Jobs waiting — Cabin tasks + chats first."
        ),
        "staff_assist_access": creator_cabin.staff_assist_access(),
        "user_data_page": "Access (Cabin HQ) — Temp-Passwort / Historie; old passwords not readable",
    }


class CabinCommandIn(BaseModel):
    message: str = ""
    priority: int = 3


class CabinTaskPatch(BaseModel):
    status: Optional[str] = None
    assignee: Optional[str] = None
    priority: Optional[int] = None
    title: Optional[str] = None


class AccessAssistIn(BaseModel):
    enabled: bool = False


@router.get("/cabin/tasks")
async def cabin_tasks(status: str = "open", user: Dict[str, Any] = Depends(require_creator)):
    from creator_cabin import creator_cabin

    items = creator_cabin.list_tasks(status or "open", 100)
    return {
        "ok": True,
        "items": items,
        "staff_assist_access": creator_cabin.staff_assist_access(),
    }


@router.post("/cabin/command")
async def cabin_command(body: CabinCommandIn, user: Dict[str, Any] = Depends(require_creator)):
    """Boss decision chat → create work-list tasks for staff (all at once)."""
    from creator_cabin import creator_cabin

    msg = (body.message or "").strip()
    if not msg:
        raise HTTPException(400, "message required")
    created = creator_cabin.create_from_boss(msg, priority=int(body.priority or 3))
    return {
        "ok": True,
        "created": created,
        "count": len(created),
        "reply": (
            f"Cabin: {len(created)} Task(s) an die Work-Liste. "
            "Staff im Raum Work arbeiten sie nach Alter/Priorität ab."
        ),
    }


@router.post("/cabin/tasks/{task_id}")
async def cabin_task_patch(
    task_id: int,
    body: CabinTaskPatch,
    user: Dict[str, Any] = Depends(require_creator),
):
    from creator_cabin import creator_cabin

    task = creator_cabin.update_task(
        int(task_id),
        status=body.status,
        assignee=body.assignee,
        priority=body.priority,
        title=body.title,
    )
    if not task:
        raise HTTPException(404, "task not found")
    return {"ok": True, "task": task}


@router.post("/cabin/tasks/{task_id}/claim")
async def cabin_task_claim(
    task_id: int,
    user: Dict[str, Any] = Depends(require_creator),
    agent: str = "nova",
):
    from creator_cabin import creator_cabin

    task = creator_cabin.update_task(int(task_id), status="doing", assignee=(agent or "nova"))
    if not task:
        raise HTTPException(404, "task not found")
    return {"ok": True, "task": task}


@router.get("/access/settings")
async def access_settings(user: Dict[str, Any] = Depends(require_creator)):
    from creator_cabin import creator_cabin

    return {
        "ok": True,
        "staff_assist_access": creator_cabin.staff_assist_access(),
        "note": "Access is creator-only. Tick staff assist to let Work staff help on Access jobs.",
    }


@router.post("/access/staff-assist")
async def access_staff_assist(body: AccessAssistIn, user: Dict[str, Any] = Depends(require_creator)):
    from creator_cabin import creator_cabin

    on = creator_cabin.set_staff_assist_access(bool(body.enabled))
    return {"ok": True, "staff_assist_access": on}


@router.post("/ai")
async def creator_ai(body: AiIn, user: Dict[str, Any] = Depends(require_creator)):
    from creator_staff import detect_agent_from_message, get_staff, local_staff_reply, parse_handoffs

    msg = (body.message or "").strip()
    ctx_block = _briefing_context()
    agent_id = detect_agent_from_message(msg, fallback=(body.agent or "nova"))
    staff = get_staff(agent_id)

    # Optional: learn from explicit boss instructions
    if body.remember or re.search(r"\b(remember|merke|merk dir|note that|notiere)\b", msg, re.I):
        try:
            from services.persona_memory import persona_memory

            persona_memory.remember(
                msg[:500],
                audience="creator",
                weight=1.2,
                meta={"by": user.get("email"), "source": "creator_ai", "agent": staff["id"]},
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
        f"{staff['system']}\n"
        f"You are stronger and more candid than the public Help AI. "
        "Structure with short headings.\n\n"
        f"LIVE OPS CONTEXT:\n{ctx_block}\n\nBOSS:\n{msg}"
    )

    analysis_files: List[Dict[str, Any]] = []
    file_note = ""
    survey_two = bool(_SURVEY_TWO.search(msg))
    survey_ask = bool(_SURVEY_ASK.search(msg))
    if survey_two or survey_ask:
        try:
            analysis_files = build_survey_report_files(user, include_pack=survey_two)
            if survey_two:
                file_note = (
                    "Two reports are ready: every submitted usability test, and an analysis of those answers only. "
                    "People who did not submit are left out.\n"
                )
            else:
                file_note = (
                    "Analysis of the submitted usability tests is ready. "
                    "Only real answers are included.\n"
                )
        except Exception as exc:
            logger.warning("survey report failed: %s", exc)
            analysis_files = []
    elif _ANALYSIS_ASK.search(msg):
        try:
            analysis_files = build_user_analysis_files(user)
            file_note = (
                "Agent half is ready. Part A is real inbox and chat evidence. "
                "Part B is blank for Gemini (FTA, FMEA, ISO 9241). "
                "No survey scores were invented.\n"
            )
        except Exception as exc:
            logger.warning("user analysis export failed: %s", exc)
            analysis_files = []

    reply = ""
    engine = "fallback"
    try:
        from services.gemini_chat import generate_chat_reply

        reply, engine = await generate_chat_reply(
            message=prompt,
            history=history,
            lang="de",
            mode="help",
            context={"creator_mode": True, "assistant": staff["id"], "staff": staff["name"]},
        )
    except Exception as exc:
        logger.warning("creator ai failed (%s): %s", staff["id"], exc)
        reply = ""
        engine = "error"

    unreachable = bool(
        re.search(r"nicht erreichbar|not available|verbindungsst[oö]rung|try again", reply or "", re.I)
    )
    if (engine or "").lower() == "error" or not (reply or "").strip() or unreachable:
        reply = local_staff_reply(staff["id"], msg, ctx_block)
        engine = "local_agent"

    if analysis_files:
        names = ", ".join(str(f.get("filename") or "") for f in analysis_files)
        reply = (file_note or "") + f"Files: {names}\n\n" + (reply or "")

    decisions: List[Dict[str, str]] = []
    if re.search(r"\*\*Ask:\*\*|Ask:", reply or "", re.I):
        decisions = [
            {"id": "yes", "label": "Ja / machen"},
            {"id": "later", "label": "Später"},
            {"id": "no", "label": "Nein"},
            {"id": "more", "label": "Mehr Details"},
        ]
    handoffs = parse_handoffs(reply or "")
    for h in handoffs[:3]:
        decisions.append(
            {
                "id": "handoff_" + h["to"],
                "label": "Handoff → " + h["to"].title(),
            }
        )

    return {
        "ok": True,
        "reply": reply,
        "engine": engine,
        "assistant": staff["id"],
        "staff": {
            "id": staff["id"],
            "name": staff["name"],
            "title": staff["title"],
            "color": staff["color"],
        },
        "decisions": decisions,
        "handoffs": handoffs,
        "workboard": _staff_workboard(),
        "files": [{"filename": f.get("filename"), "format": f.get("format")} for f in analysis_files],
    }


# ─── Creator Control: users + 4 page gates (location/payment/markets/liste) ───


class PagePolicyIn(BaseModel):
    policy: Dict[str, Any] = Field(default_factory=dict)


class WarnIn(BaseModel):
    message: str = Field(..., min_length=2, max_length=500)
    send_email: bool = True


class LimitIn(BaseModel):
    limits: Dict[str, bool] = Field(default_factory=dict)
    note: str = ""


class StatusInUser(BaseModel):
    status: str = Field(..., description="ok|warned|limited|banned")
    note: str = ""


class DeleteIn(BaseModel):
    confirm: str = Field(..., description='Must be DELETE')
    wipe: bool = True


class TempPasswordIn(BaseModel):
    password: str = ""
    send_email: bool = True


class HelpCodeIn(BaseModel):
    send_email: bool = True


def _account_help_diagnosis(email: str) -> Dict[str, Any]:
    """Look at account state and suggest fixes. Never exposes password hashes."""
    from auth_api import db_exec
    from creator_moderation import creator_moderation

    email = (email or "").strip().lower()
    row = None
    try:
        row = db_exec(
            "SELECT email, name, user_id, verified, address, pass_hash, otp_code, otp_expires, otp_purpose, "
            "stripe_customer_id, auth_providers FROM users WHERE email = ?",
            (email,),
            fetch="one",
        )
    except Exception:
        row = db_exec(
            "SELECT email, name, user_id, verified, address, pass_hash, otp_code, otp_expires, otp_purpose "
            "FROM users WHERE email = ?",
            (email,),
            fetch="one",
        )
    mod = creator_moderation.get_user(email)
    problems: List[str] = []
    solutions: List[Dict[str, str]] = []

    if not row:
        problems.append("Kein Konto mit dieser E-Mail in der Datenbank.")
        solutions.append(
            {
                "id": "missing",
                "title": "Konto fehlt",
                "fix": "Nutzer muss sich neu registrieren (Signup + Verify-Code).",
            }
        )
        return {
            "email": email,
            "exists": False,
            "account": None,
            "mod": mod,
            "problems": problems,
            "solutions": solutions,
        }

    verified = int(row.get("verified") or 0) == 1
    has_pass = bool((row.get("pass_hash") or "").strip())
    otp_purpose = (row.get("otp_purpose") or "").strip()
    otp_exp = int(row.get("otp_expires") or 0)
    otp_pending = bool((row.get("otp_code") or "").strip()) and otp_exp > int(time.time())
    otp_expired = bool((row.get("otp_code") or "").strip()) and otp_exp <= int(time.time())
    providers = (row.get("auth_providers") or "").strip()
    status = (mod.get("status") or "ok").strip().lower()

    if not verified:
        problems.append("E-Mail ist nicht verifiziert — Login kann blockiert sein.")
        solutions.append(
            {
                "id": "force_verify",
                "title": "Sofort verifizieren",
                "fix": "Creator kann das Konto freischalten (Force Verify).",
            }
        )
        solutions.append(
            {
                "id": "verify_code",
                "title": "Verify-Code neu senden / anzeigen",
                "fix": "Neuen 6-stelligen Code erzeugen und dem Nutzer geben oder per Mail schicken.",
            }
        )
    if not has_pass:
        problems.append("Kein Passwort gesetzt (evtl. nur Social-Login).")
        solutions.append(
            {
                "id": "temp_password",
                "title": "Temp-Passwort setzen",
                "fix": "Neues Passwort erzeugen — du siehst es einmal und kannst es dem Nutzer geben.",
            }
        )
    if status == "banned":
        problems.append("Konto ist gesperrt (Creator ban).")
        solutions.append(
            {
                "id": "unban",
                "title": "Entsperren",
                "fix": "Status auf ok setzen, dann kann der Nutzer wieder einloggen.",
            }
        )
    if status == "limited":
        problems.append("Konto hat Seiten-Limits (Standort/Zahlung/Märkte/Liste).")
        solutions.append(
            {
                "id": "clear_limits",
                "title": "Limits entfernen",
                "fix": "Limits zurücksetzen oder einzelne Seiten wieder freigeben.",
            }
        )
    if otp_expired:
        problems.append(f"Alter OTP ({otp_purpose or 'unbekannt'}) ist abgelaufen.")
        solutions.append(
            {
                "id": "reset_code",
                "title": "Reset-Code neu",
                "fix": "Neuen Passwort-Reset-Code erzeugen und dem Nutzer geben.",
            }
        )
    if otp_pending:
        problems.append(f"Offener OTP aktiv: purpose={otp_purpose}.")
        solutions.append(
            {
                "id": "show_or_refresh_otp",
                "title": "Code erneuern",
                "fix": "Alten Code ungültig machen und neuen Code anzeigen/mailen.",
            }
        )
    if has_pass and verified and status == "ok":
        solutions.append(
            {
                "id": "temp_password",
                "title": "Passwort zurücksetzen (Temp)",
                "fix": "Wenn der Nutzer sein Passwort vergessen hat: neues Temp-Passwort setzen und ihm einmalig mitteilen.",
            }
        )
        solutions.append(
            {
                "id": "reset_code",
                "title": "Reset-Code für Self-Service",
                "fix": "6-stelligen Code erzeugen — Nutzer setzt Passwort selbst unter Konto → Passwort vergessen.",
            }
        )

    if not problems:
        problems.append("Keine kritischen Blocker — Standard Login sollte gehen.")

    account = {
        "email": row.get("email"),
        "name": row.get("name") or "",
        "user_id": row.get("user_id") or "",
        "verified": verified,
        "has_password": has_pass,
        "has_address": bool((row.get("address") or "").strip()),
        "address": (row.get("address") or "")[:200],
        "auth_providers": providers,
        "stripe_customer_id": bool(row.get("stripe_customer_id")),
        "otp_purpose": otp_purpose,
        "otp_pending": otp_pending,
        "otp_expired": otp_expired,
        "password_readable": False,
        "password_note": "Alte Passwörter sind gehasht und nicht einsehbar. Du kannst nur ein neues Temp-Passwort setzen und es dem Nutzer einmalig geben.",
    }
    return {
        "email": email,
        "exists": True,
        "account": account,
        "mod": mod,
        "problems": problems,
        "solutions": solutions,
    }


@router.get("/control/pages")
async def control_pages(user: Dict[str, Any] = Depends(require_creator)):
    from creator_moderation import creator_moderation

    return {"ok": True, "pages": creator_moderation.all_pages()}


@router.post("/control/pages/{page}")
async def control_set_page(
    page: str,
    body: PagePolicyIn,
    user: Dict[str, Any] = Depends(require_creator),
):
    from creator_moderation import PAGES, creator_moderation

    page = (page or "").strip().lower()
    if page not in PAGES:
        raise HTTPException(400, "page must be location|payment|markets|liste")
    try:
        pol = creator_moderation.set_page(page, body.policy or {}, actor=user.get("email") or "")
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True, "page": page, "policy": pol}


@router.get("/control/users")
async def control_users(
    q: str = "",
    limit: int = 80,
    user: Dict[str, Any] = Depends(require_creator),
):
    from auth_api import db_exec
    from creator_moderation import creator_moderation

    limit = max(1, min(200, int(limit or 80)))
    q = (q or "").strip().lower()
    try:
        if q:
            rows = db_exec(
                "SELECT email, name, user_id, verified, address FROM users "
                "WHERE lower(email) LIKE ? OR lower(name) LIKE ? ORDER BY email LIMIT ?",
                (f"%{q}%", f"%{q}%", limit),
                fetch="all",
            ) or []
        else:
            rows = db_exec(
                "SELECT email, name, user_id, verified, address FROM users ORDER BY email LIMIT ?",
                (limit,),
                fetch="all",
            ) or []
    except Exception as exc:
        logger.warning("control users list failed: %s", exc)
        rows = []

    moderated = {m["email"]: m for m in creator_moderation.list_moderated(300)}
    out = []
    for r in rows:
        email = (r.get("email") or "").strip().lower()
        mod = moderated.get(email) or creator_moderation.get_user(email)
        out.append(
            {
                "email": email,
                "name": r.get("name") or "",
                "user_id": r.get("user_id") or "",
                "verified": int(r.get("verified") or 0) == 1,
                "has_address": bool((r.get("address") or "").strip()),
                "is_creator": is_creator_email(email),
                "mod": {
                    "status": mod.get("status") or "ok",
                    "warnings": len(mod.get("warnings") or []),
                    "limits": mod.get("limits") or {},
                    "note": mod.get("note") or "",
                },
            }
        )
    # Also surface moderated emails not in DB slice
    known = {u["email"] for u in out}
    for email, mod in moderated.items():
        if email in known:
            continue
        if q and q not in email:
            continue
        out.append(
            {
                "email": email,
                "name": "",
                "user_id": "",
                "verified": False,
                "has_address": False,
                "is_creator": is_creator_email(email),
                "mod": {
                    "status": mod.get("status") or "ok",
                    "warnings": len(mod.get("warnings") or []),
                    "limits": mod.get("limits") or {},
                    "note": mod.get("note") or "",
                },
            }
        )
    return {"ok": True, "users": out[:limit]}


@router.get("/control/users/{email}")
async def control_user_detail(email: str, user: Dict[str, Any] = Depends(require_creator)):
    from auth_api import db_exec
    from creator_moderation import creator_moderation

    email = (email or "").strip().lower()
    help_pack = _account_help_diagnosis(email)
    history: List[Dict[str, Any]] = []
    try:
        tickets = (
            db_exec(
                "SELECT id, status, priority, pinned, preview, message, updated_at, created_at, assigned_agent "
                "FROM support_tickets WHERE lower(email) = ? ORDER BY updated_at DESC LIMIT 12",
                (email,),
                fetch="all",
            )
            or []
        )
        for t in tickets:
            history.append(
                {
                    "type": "inquiry",
                    "id": t.get("id"),
                    "status": t.get("status"),
                    "priority": t.get("priority"),
                    "preview": (t.get("preview") or t.get("message") or "")[:160],
                    "updated_at": t.get("updated_at"),
                    "assigned_agent": t.get("assigned_agent") or "",
                }
            )
    except Exception:
        pass
    try:
        feedback = [
            i
            for i in _inbox_items(80)
            if (i.get("user_email") or "").strip().lower() == email
        ][:8]
        for i in feedback:
            history.append(
                {
                    "type": i.get("kind") or "feedback",
                    "id": i.get("id"),
                    "status": i.get("status"),
                    "preview": (i.get("message") or "")[:160],
                    "updated_at": i.get("created_at"),
                }
            )
    except Exception:
        pass
    return {
        "ok": True,
        "user": help_pack.get("account"),
        "mod": help_pack.get("mod"),
        "help": help_pack,
        "history": history,
        "is_creator": is_creator_email(email),
        "runtime": creator_moderation.runtime_for(email),
        "password_note": "Alte Passwörter sind gehasht und nie lesbar. Nutze Temp-Passwort oder Reset-Code.",
    }


@router.get("/control/users/{email}/help")
async def control_user_help(email: str, user: Dict[str, Any] = Depends(require_creator)):
    return {"ok": True, **_account_help_diagnosis((email or "").strip().lower())}


@router.post("/control/users/{email}/help/temp-password")
async def control_temp_password(
    email: str,
    body: TempPasswordIn,
    user: Dict[str, Any] = Depends(require_creator),
):
    """Set a new password the creator can tell the user once. Old passwords are never readable."""
    import secrets as _secrets

    from auth_api import MIN_PASSWORD_LEN, _password_ok, db_exec, hash_password

    email = (email or "").strip().lower()
    if is_creator_email(email) and (user.get("email") or "").strip().lower() != email:
        raise HTTPException(400, "Other creators' passwords are protected.")
    row = db_exec("SELECT email, name FROM users WHERE email = ?", (email,), fetch="one")
    if not row:
        raise HTTPException(404, "User not found.")

    pwd = (body.password or "").strip()
    if not pwd:
        # Readable temp password for phone support
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
        pwd = "Sparlio-" + "".join(_secrets.choice(alphabet) for _ in range(10))
    err = _password_ok(pwd)
    if err:
        raise HTTPException(400, err)

    db_exec(
        "UPDATE users SET pass_hash=?, verified=1, otp_code='', otp_expires=0, otp_purpose='' WHERE email=?",
        (hash_password(pwd), email),
    )
    emailed = False
    if body.send_email:
        try:
            html = (
                f"<div style='font-family:system-ui,sans-serif;color:#163020'>"
                f"<h2>Neues temporäres Passwort</h2>"
                f"<p>Hallo {row.get('name') or ''},</p>"
                f"<p>Dein sparlio.-Support hat ein temporäres Passwort gesetzt:</p>"
                f"<p style='font-size:18px;font-weight:800;letter-spacing:0.04em'><code>{pwd}</code></p>"
                f"<p>Bitte melde dich an und ändere es unter Konto → Passwort ändern.</p>"
                f"<p style='color:#64748b;font-size:13px'>— sparlio. Creator Ops</p></div>"
            )
            await send_email(
                email,
                "sparlio. — temporäres Passwort",
                html,
                f"Temporäres Passwort: {pwd}\nBitte danach ändern.",
            )
            emailed = True
        except Exception as exc:
            logger.warning("temp password email failed: %s", exc)

    admin_store.add_log(
        message=f"temp-password:{email}",
        level="warn",
        kind="creator_help",
        meta={"email": email, "by": user.get("email"), "emailed": emailed, "len": len(pwd)},
    )
    return {
        "ok": True,
        "email": email,
        "temporary_password": pwd,
        "emailed": emailed,
        "note": "Zeig/sag dieses Passwort dem Nutzer einmalig. Es wird nicht erneut gespeichert lesbar.",
        "min_len": MIN_PASSWORD_LEN,
    }


@router.post("/control/users/{email}/help/reset-code")
async def control_reset_code(
    email: str,
    body: HelpCodeIn,
    user: Dict[str, Any] = Depends(require_creator),
):
    import secrets as _secrets

    from auth_api import db_exec, hash_otp

    email = (email or "").strip().lower()
    row = db_exec("SELECT email, name FROM users WHERE email = ?", (email,), fetch="one")
    if not row:
        raise HTTPException(404, "User not found.")
    code = f"{_secrets.randbelow(900000) + 100000}"
    expires = int(time.time()) + 600
    db_exec(
        "UPDATE users SET otp_code=?, otp_expires=?, otp_purpose='reset' WHERE email=?",
        (hash_otp(code), expires, email),
    )
    emailed = False
    if body.send_email:
        try:
            html = (
                f"<div style='font-family:system-ui,sans-serif;color:#163020'>"
                f"<h2>Passwort zurücksetzen</h2>"
                f"<p>Dein Code: <strong style='font-size:20px'>{code}</strong></p>"
                f"<p>Gültig 10 Minuten. Unter Konto → Passwort vergessen eingeben.</p></div>"
            )
            await send_email(email, "sparlio. — Reset-Code", html, f"Reset-Code: {code}")
            emailed = True
        except Exception as exc:
            logger.warning("reset code email failed: %s", exc)
    admin_store.add_log(
        message=f"reset-code:{email}",
        level="info",
        kind="creator_help",
        meta={"email": email, "by": user.get("email"), "emailed": emailed},
    )
    return {
        "ok": True,
        "email": email,
        "reset_code": code,
        "expires_in_sec": 600,
        "emailed": emailed,
        "how": "Nutzer: Konto → Passwort vergessen → Code + neues Passwort.",
    }


@router.post("/control/users/{email}/help/verify-code")
async def control_verify_code(
    email: str,
    body: HelpCodeIn,
    user: Dict[str, Any] = Depends(require_creator),
):
    import secrets as _secrets

    from auth_api import db_exec, hash_otp

    email = (email or "").strip().lower()
    row = db_exec("SELECT email, name FROM users WHERE email = ?", (email,), fetch="one")
    if not row:
        raise HTTPException(404, "User not found.")
    code = f"{_secrets.randbelow(900000) + 100000}"
    expires = int(time.time()) + 600
    db_exec(
        "UPDATE users SET otp_code=?, otp_expires=?, otp_purpose='verify' WHERE email=?",
        (hash_otp(code), expires, email),
    )
    emailed = False
    if body.send_email:
        try:
            html = (
                f"<div style='font-family:system-ui,sans-serif;color:#163020'>"
                f"<h2>E-Mail bestätigen</h2>"
                f"<p>Dein Code: <strong style='font-size:20px'>{code}</strong></p>"
                f"<p>Unter Konto → Code eingeben.</p></div>"
            )
            await send_email(email, "sparlio. — Bestätigungscode", html, f"Verify-Code: {code}")
            emailed = True
        except Exception as exc:
            logger.warning("verify code email failed: %s", exc)
    admin_store.add_log(
        message=f"verify-code:{email}",
        level="info",
        kind="creator_help",
        meta={"email": email, "by": user.get("email"), "emailed": emailed},
    )
    return {"ok": True, "email": email, "verify_code": code, "expires_in_sec": 600, "emailed": emailed}


@router.post("/control/users/{email}/help/force-verify")
async def control_force_verify(email: str, user: Dict[str, Any] = Depends(require_creator)):
    from auth_api import db_exec

    email = (email or "").strip().lower()
    row = db_exec("SELECT email FROM users WHERE email = ?", (email,), fetch="one")
    if not row:
        raise HTTPException(404, "User not found.")
    db_exec(
        "UPDATE users SET verified=1, otp_code='', otp_expires=0, otp_purpose='' WHERE email=?",
        (email,),
    )
    admin_store.add_log(
        message=f"force-verify:{email}",
        level="info",
        kind="creator_help",
        meta={"email": email, "by": user.get("email")},
    )
    return {"ok": True, "email": email, "verified": True}


@router.post("/control/users/{email}/warn")
async def control_warn(email: str, body: WarnIn, user: Dict[str, Any] = Depends(require_creator)):
    from creator_moderation import creator_moderation

    email = (email or "").strip().lower()
    if is_creator_email(email):
        raise HTTPException(400, "Creator account cannot be warned.")
    mod = creator_moderation.warn_user(email, body.message, actor=user.get("email") or "")
    emailed = False
    if body.send_email and "@" in email:
        try:
            html = (
                f"<div style='font-family:system-ui,sans-serif;color:#163020'>"
                f"<h2>Hinweis von sparlio.</h2>"
                f"<p>{body.message}</p>"
                f"<p style='color:#64748b;font-size:13px'>— sparlio. Creator Ops</p></div>"
            )
            await send_email(email, "sparlio. — wichtiger Hinweis zu deinem Konto", html, body.message)
            emailed = True
        except Exception as exc:
            logger.warning("warn email failed: %s", exc)
    admin_store.add_log(
        message=f"warn:{email}:{body.message[:200]}",
        level="warn",
        kind="creator_mod",
        meta={"email": email, "by": user.get("email"), "emailed": emailed},
    )
    return {"ok": True, "mod": mod, "emailed": emailed}


@router.post("/control/users/{email}/limit")
async def control_limit(email: str, body: LimitIn, user: Dict[str, Any] = Depends(require_creator)):
    from creator_moderation import PAGES, creator_moderation

    email = (email or "").strip().lower()
    if is_creator_email(email):
        raise HTTPException(400, "Creator account cannot be limited.")
    limits = {k: bool(v) for k, v in (body.limits or {}).items() if k in PAGES}
    mod = creator_moderation.limit_user(email, limits, note=body.note or "", actor=user.get("email") or "")
    admin_store.add_log(
        message=f"limit:{email}",
        level="info",
        kind="creator_mod",
        meta={"email": email, "limits": limits, "by": user.get("email")},
    )
    return {"ok": True, "mod": mod}


@router.post("/control/users/{email}/status")
async def control_status(email: str, body: StatusInUser, user: Dict[str, Any] = Depends(require_creator)):
    from creator_moderation import creator_moderation

    email = (email or "").strip().lower()
    if is_creator_email(email):
        raise HTTPException(400, "Creator account status is protected.")
    try:
        mod = creator_moderation.set_status(
            email, body.status, note=body.note or "", actor=user.get("email") or ""
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    admin_store.add_log(
        message=f"status:{body.status}:{email}",
        level="warn" if body.status == "banned" else "info",
        kind="creator_mod",
        meta={"email": email, "status": body.status, "by": user.get("email")},
    )
    return {"ok": True, "mod": mod}


@router.post("/control/users/{email}/delete")
async def control_delete(email: str, body: DeleteIn, user: Dict[str, Any] = Depends(require_creator)):
    from auth_api import db_exec
    from creator_moderation import creator_moderation
    from support_api import _delete_user_data

    email = (email or "").strip().lower()
    if is_creator_email(email):
        raise HTTPException(400, "Creator account cannot be deleted here.")
    if (body.confirm or "").strip().upper() != "DELETE":
        raise HTTPException(400, 'Type DELETE to confirm.')
    row = db_exec(
        "SELECT email, user_id FROM users WHERE email = ?",
        (email,),
        fetch="one",
    )
    counts: Dict[str, Any] = {}
    if body.wipe and row:
        uid = (row.get("user_id") or "").strip() or email
        counts = _delete_user_data(email, uid)
    elif not body.wipe:
        creator_moderation.set_status(email, "banned", note="Soft-delete / banned", actor=user.get("email") or "")
        counts = {"banned": 1}
    else:
        creator_moderation.clear_user(email, actor=user.get("email") or "")
        counts = {"missing": 1}
    creator_moderation.clear_user(email, actor=user.get("email") or "")
    admin_store.add_log(
        message=f"delete:{email}",
        level="error",
        kind="creator_mod",
        meta={"email": email, "by": user.get("email"), "counts": counts, "wipe": body.wipe},
    )
    return {"ok": True, "deleted": email, "counts": counts}


# ─── Desk: email customer + PDF/Excel accountant docs ───────────────────────


class StaffEmailIn(BaseModel):
    to_email: str = Field(..., min_length=3, max_length=200)
    subject: str = Field(default="", max_length=200)
    body: str = Field(..., min_length=1, max_length=8000)
    agent: str = "mira"
    in_reply_to: str = ""


class DocsExportIn(BaseModel):
    kind: str = Field(
        default="ops_report",
        description="ops_report|inbox_crm|users_crm|moderation|full_pack|user_analysis|survey_pack|survey_analysis",
    )
    formats: List[str] = Field(default_factory=lambda: ["pdf", "xlsx"])
    title: str = ""


@router.post("/desk/email")
async def desk_send_email(body: StaffEmailIn, user: Dict[str, Any] = Depends(require_creator)):
    """Turn boss/staff reply into a customer email and send (Brevo/Resend)."""
    to_email = (body.to_email or "").strip().lower()
    if "@" not in to_email:
        raise HTTPException(400, "Ungültige E-Mail.")
    subject = (body.subject or "").strip() or "Nachricht von sparlio. Support"
    text = (body.body or "").strip()
    agent = (body.agent or "mira").strip().lower()
    html = (
        f"<div style='font-family:system-ui,sans-serif;color:#163020;line-height:1.5'>"
        f"<p>{text.replace(chr(10), '<br/>')}</p>"
        f"<p style='color:#64748b;font-size:13px;margin-top:24px'>— sparlio. · {agent.title()} (Creator Ops)</p>"
        f"</div>"
    )
    try:
        await send_email(to_email, subject, html, text)
    except Exception as exc:
        logger.warning("desk email failed: %s", exc)
        raise HTTPException(502, "E-Mail Versand fehlgeschlagen.") from exc

    admin_store.add_log(
        message=text[:4000],
        level="info",
        kind="creator_out",
        meta={
            "to_email": to_email,
            "subject": subject,
            "from_creator": user.get("email"),
            "agent": agent,
            "in_reply_to": body.in_reply_to or "",
            "emailed": True,
            "reply_id": "cr_" + uuid.uuid4().hex[:12],
            "created_at": time.time(),
        },
    )
    if body.in_reply_to:
        admin_store.add_log(
            message="status:replied",
            level="info",
            kind=_STATUS_KIND,
            meta={
                "item_id": str(body.in_reply_to),
                "status": "replied",
                "by": user.get("email"),
                "at": time.time(),
            },
        )
    return {"ok": True, "to": to_email, "subject": subject, "emailed": True, "agent": agent}


_ANALYSIS_ASK = re.compile(
    r"(user\s*analy[sz]|nutzeranalyse|analysis report|analysebericht|"
    r"mach(?:e)?\s+(?:einen\s+)?(?:report|bericht)|report for gemini|für gemini|for gemini)",
    re.I,
)


def build_user_analysis_files(user: Dict[str, Any]) -> List[Dict[str, Any]]:
    """What Ops can prove from live messages. Expert scores stay blank for Gemini."""
    from creator_docs import write_excel, write_pdf

    stamp = int(time.time())
    board = _staff_workboard()
    items = _inbox_items(200)
    inbound = [i for i in items if i.get("direction") == "in"]
    by_kind: Dict[str, int] = {}
    for item in inbound:
        key = str(item.get("kind") or "feedback")
        by_kind[key] = by_kind.get(key, 0) + 1
    jobs = board.get("jobs") or []

    lines = [
        f"Built: {time.strftime('%Y-%m-%d %H:%M')}",
        f"By: {user.get('email') or 'creator'}",
        "",
        "HOW TO USE THIS FILE",
        "Part A is filled by Creator Ops from real inbox and chat messages.",
        "Part B is empty on purpose. Paste this file into Gemini and ask it to draft",
        "the Bedien-FTA, Bedien-Prozess-FMEA, and DIN EN ISO 9241-110 text.",
        "Gemini must not invent survey scores. If a count is 0, say so.",
        "",
        "PART A — AGENT FILLED",
        f"Open chats: {board.get('open_chats', 0)}",
        f"Open bugs: {board.get('open_bugs', 0)}",
        f"Open ideas: {board.get('open_ideas', 0)}",
        f"Other open notes: {board.get('open_other', 0)}",
        f"Inbound messages in this export: {len(inbound)}",
        "Counts by kind: " + (", ".join(f"{k}={n}" for k, n in sorted(by_kind.items())) or "none"),
        "",
        "Open chats",
    ]
    if not jobs:
        lines.append("- none")
    for job in jobs[:24]:
        lines.append(
            f"- #{job.get('id')} P{job.get('priority')} pin={job.get('pinned')} "
            f"{job.get('email') or 'anon'}: {(job.get('preview') or '')[:180]}"
        )
    lines.append("")
    lines.append("Inbound messages")
    if not inbound:
        lines.append("- none yet. Gemini has no user evidence to score.")
    for item in inbound[:60]:
        when = item.get("created_at") or ""
        lines.append(
            f"- #{item.get('id')} [{item.get('kind')}|{item.get('status')}] "
            f"{item.get('user_email') or 'anon'} {when}: {(item.get('message') or '')[:240]}"
        )
    lines.extend(
        [
            "",
            "PART B — FOR GEMINI (leave blank until you paste this file)",
            "1. Bedien-FTA: top event, OR/AND gates, basic events. No probabilities.",
            "2. Bedien-Prozess-FMEA: only failures supported by Part A. Columns S O D and RPZ.",
            "3. DIN EN ISO 9241-110: seven principles. Say when evidence is missing.",
            "4. User-test scores: do not fill. The January field log is separate.",
            "5. Safety notices and a six-step manual may be drafted from Part A only.",
        ]
    )
    files = [
        write_pdf(
            "Sparlio user analysis — agent half",
            lines,
            filename=f"user_analysis_{stamp}.pdf",
        )
    ]
    headers = ["id", "created_at", "kind", "status", "email", "page", "message"]
    rows = [
        [
            i.get("id"),
            i.get("created_at"),
            i.get("kind"),
            i.get("status"),
            i.get("user_email") or "",
            i.get("page") or "",
            (i.get("message") or "")[:500],
        ]
        for i in inbound
    ]
    files.append(
        write_excel(
            headers,
            rows,
            filename=f"user_analysis_{stamp}.xlsx",
            sheet_name="Agent facts",
        )
    )
    return files


_SURVEY_TWO = re.compile(
    r"(2\s*reports?|zwei\s+berichte|combine\s+all|alle[n]?\s+pdf|zusammen.{0,24}pdf)",
    re.I,
)
_SURVEY_ASK = re.compile(
    r"(usability|umfrage|nutzertest|user\s*survey|"
    r"(analys\w*|report|bericht|pdf).{0,48}(these|theses|diesen|dieser)|"
    r"(these|theses|diesen).{0,48}(analys\w*|report|bericht|pdf))",
    re.I,
)

_Q_NAMES = (
    "1 Aufgabenangemessenheit: shopping planning",
    "2 Aufgabenangemessenheit: no unnecessary steps",
    "3 Selbstbeschreibungsfaehigkeit: buttons and icons",
    "4 Selbstbeschreibungsfaehigkeit: next action",
    "5 Erwartungskonformitaet: reacts as expected",
    "6 Erwartungskonformitaet: consistent views",
    "7 Erlernbarkeit: learned quickly",
    "8 Erlernbarkeit: discovered functions",
    "9 Steuerbarkeit: own the flow",
    "10 Steuerbarkeit: change or interrupt",
    "11 Robustheit: mistakes easy to correct",
    "12 Robustheit: helps avoid mistakes",
    "13 Benutzerbindung: pleasant to use",
    "14 Benutzerbindung: would use daily",
    "15 Individualisierbarkeit: adapt the display",
    "16 Individualisierbarkeit: options are enough",
)
_PRINCIPLES = (
    ("Aufgabenangemessenheit", 1, 2),
    ("Selbstbeschreibungsfaehigkeit", 3, 4),
    ("Erwartungskonformitaet", 5, 6),
    ("Erlernbarkeit", 7, 8),
    ("Steuerbarkeit", 9, 10),
    ("Robustheit gegen Benutzungsfehler", 11, 12),
    ("Benutzerbindung", 13, 14),
    ("Individualisierbarkeit Zusatz", 15, 16),
)
_TASKS = (
    "T1 list with 5 items",
    "T2 compare two markets",
    "T3 find an offer",
    "T4 delete and restore",
    "T5 change text size",
    "T6 recipe for 2 people",
    "T7 alternative ingredient",
    "T8 pickup and payment, no pay",
    "T9 change address (extra)",
)


def _pdf_safe(text: Any) -> str:
    return str(text if text is not None else "").encode("latin-1", "replace").decode("latin-1")


def _survey_submissions(limit: int = 500) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for item in _inbox_items(limit):
        if item.get("direction") != "in" or item.get("kind") != "usability":
            continue
        meta = item.get("meta") or {}
        survey = dict(meta.get("survey") or {})
        survey["id"] = item.get("id")
        survey["created_at"] = survey.get("created_at") or item.get("created_at")
        survey["user_email"] = meta.get("user_email") or item.get("user_email") or ""
        rows.append(survey)
    rows.sort(key=lambda row: float(row.get("created_at") or 0))
    return rows


def _mean(values: List[float]) -> Optional[float]:
    if not values:
        return None
    return round(sum(values) / len(values), 2)


def build_survey_report_files(user: Dict[str, Any], include_pack: bool = True) -> List[Dict[str, Any]]:
    """Two creator files from real usability submissions. Missing people stay blank."""
    from creator_docs import write_excel, write_pdf

    stamp = int(time.time())
    surveys = _survey_submissions()
    files: List[Dict[str, Any]] = []

    if include_pack:
        pack = [
            _pdf_safe(f"Built: {time.strftime('%Y-%m-%d %H:%M')}"),
            _pdf_safe(f"By: {user.get('email') or 'creator'}"),
            _pdf_safe(f"Submitted surveys: {len(surveys)}"),
            "Each section is one person who pressed Submit.",
            "People who never submitted are not listed.",
            "",
        ]
        if not surveys:
            pack.append("No usability tests have been submitted.")
        for survey in surveys:
            when = survey.get("created_at")
            try:
                stamp_txt = time.strftime("%Y-%m-%d %H:%M", time.localtime(float(when)))
            except Exception:
                stamp_txt = str(when or "")
            pack.extend(
                [
                    "-----",
                    _pdf_safe(
                        f"#{survey.get('id')} {survey.get('participant_id') or '(no id)'} "
                        f"{stamp_txt} lang={survey.get('language') or '-'}"
                    ),
                    _pdf_safe(
                        f"completed={survey.get('completed') or '-'} "
                        f"minutes={survey.get('minutes') if survey.get('minutes') is not None else '-'}"
                    ),
                ]
            )
            tasks = survey.get("tasks") or []
            pack.append(
                "tasks="
                + "".join(
                    ("Y" if idx < len(tasks) and tasks[idx] else "N")
                    for idx in range(9)
                )
            )
            notes = survey.get("task_notes") or []
            for idx in range(9):
                note = notes[idx] if idx < len(notes) else ""
                if note:
                    pack.append(_pdf_safe(f"T{idx + 1} help/mistake: {note}"))
            for idx, name in enumerate(_Q_NAMES, start=1):
                pack.append(_pdf_safe(f"{name}: {survey.get('q' + str(idx)) if survey.get('q' + str(idx)) is not None else '-'}"))
            pack.extend(
                [
                    _pdf_safe(f"Useful: {survey.get('d1') or '-'}"),
                    _pdf_safe(f"Hesitated: {survey.get('d2') or '-'}"),
                    _pdf_safe(f"Improve: {survey.get('d3') or '-'}"),
                    _pdf_safe(f"Trust prices and stock: {survey.get('d4') or '-'}"),
                    "",
                ]
            )
        files.append(
            write_pdf(
                "Sparlio usability surveys",
                pack,
                filename=f"usability_surveys_{stamp}.pdf",
            )
        )

    analysis = [
        _pdf_safe(f"Built: {time.strftime('%Y-%m-%d %H:%M')}"),
        _pdf_safe(f"By: {user.get('email') or 'creator'}"),
        f"Real submissions: {len(surveys)}",
        "Means use only people who submitted that question.",
        "Only real submissions are counted. Do not invent scores.",
        "T9 is extra and is counted separately from T1-T8.",
        "",
    ]
    for idx, name in enumerate(_Q_NAMES, start=1):
        vals = [float(s.get("q" + str(idx))) for s in surveys if isinstance(s.get("q" + str(idx)), (int, float))]
        avg = _mean(vals)
        analysis.append(f"{name}: n={len(vals)} mean={avg if avg is not None else '-'}")
    analysis.append("")
    analysis.append("Principle means use both items of that principle.")
    for label, first, second in _PRINCIPLES:
        vals = []
        for survey in surveys:
            for idx in (first, second):
                value = survey.get("q" + str(idx))
                if isinstance(value, (int, float)):
                    vals.append(float(value))
        avg = _mean(vals)
        analysis.append(f"{label}: n={len(vals)} mean={avg if avg is not None else '-'}")
    analysis.append("")
    analysis.append("Tasks marked done")
    for idx, label in enumerate(_TASKS):
        done = 0
        seen = 0
        for survey in surveys:
            tasks = survey.get("tasks") or []
            if idx < len(tasks):
                seen += 1
                if tasks[idx]:
                    done += 1
        analysis.append(f"{label}: {done}/{seen}")
    analysis.append("")
    analysis.append("Debrief, one line per submission")
    if not surveys:
        analysis.append("No debrief yet.")
    for survey in surveys:
        analysis.append(
            _pdf_safe(
                f"{survey.get('participant_id') or survey.get('id')}: "
                f"useful={survey.get('d1') or '-'} | "
                f"hesitated={survey.get('d2') or '-'} | "
                f"improve={survey.get('d3') or '-'} | "
                f"trust={survey.get('d4') or '-'}"
            )
        )
    files.append(
        write_pdf(
            "Sparlio usability analysis",
            analysis,
            filename=f"usability_analysis_{stamp}.pdf",
        )
    )
    headers = [
        "id",
        "created_at",
        "language",
        "participant_id",
        "completed",
        "minutes",
        "q1",
        "q2",
        "q3",
        "q4",
        "q5",
        "q6",
        "q7",
        "q8",
        "q9",
        "q10",
        "q11",
        "q12",
        "q13",
        "q14",
        "q15",
        "q16",
        "d1",
        "d2",
        "d3",
        "d4",
        "email",
    ]
    rows = []
    for survey in surveys:
        row = []
        for key in headers:
            if key == "email":
                value = survey.get("user_email")
            else:
                value = survey.get(key)
            row.append("" if value is None else value)
        rows.append(row)
    files.append(
        write_excel(
            headers,
            rows,
            filename=f"usability_analysis_{stamp}.xlsx",
            sheet_name="User Survey",
        )
    )
    return files


@router.post("/desk/export")
async def desk_export(body: DocsExportIn, user: Dict[str, Any] = Depends(require_creator)):
    """Accountant pack: PDF report and/or Excel CRM sheets."""
    from creator_docs import write_excel, write_json_doc, write_pdf
    from creator_moderation import creator_moderation

    kind = (body.kind or "ops_report").strip().lower()
    formats = [str(f).lower() for f in (body.formats or ["pdf", "xlsx"])]
    title = (body.title or "").strip() or f"Sparlio {kind} {_stamp_title()}"
    files: List[Dict[str, Any]] = []

    if kind == "user_analysis":
        files.extend(build_user_analysis_files(user))
    elif kind == "survey_pack":
        files.extend(build_survey_report_files(user, include_pack=True))
    elif kind == "survey_analysis":
        files.extend(build_survey_report_files(user, include_pack=False))

    ctx = _briefing_context()
    inbox = _inbox_items(200)
    inbound = [i for i in inbox if i.get("direction") == "in"]

    if kind in ("ops_report", "full_pack"):
        lines = [
            f"Erstellt: {time.strftime('%Y-%m-%d %H:%M')}",
            f"Von: {user.get('email')}",
            "",
            "=== LIVE OPS CONTEXT ===",
            *ctx.splitlines(),
            "",
            "=== OPEN INBOUND (summary) ===",
        ]
        for i in inbound[:40]:
            lines.append(
                f"#{i.get('id')} [{i.get('kind')}|{i.get('status')}] "
                f"{(i.get('user_email') or 'anon')} · {(i.get('message') or '')[:120]}"
            )
        if "pdf" in formats:
            files.append(write_pdf(title, lines, filename=f"ops_report_{int(time.time())}.pdf"))
        if "json" in formats:
            files.append(
                write_json_doc(
                    {"title": title, "context": ctx, "inbound": inbound[:80]},
                    filename=f"ops_report_{int(time.time())}.json",
                )
            )

    if kind in ("inbox_crm", "full_pack"):
        headers = ["id", "created_at", "kind", "status", "rating", "email", "page", "direction", "message"]
        rows = []
        for i in inbox:
            rows.append(
                [
                    i.get("id"),
                    i.get("created_at"),
                    i.get("kind"),
                    i.get("status"),
                    i.get("rating"),
                    i.get("user_email") or "",
                    i.get("page") or "",
                    i.get("direction"),
                    (i.get("message") or "")[:500],
                ]
            )
        if "xlsx" in formats or "csv" in formats:
            files.append(
                write_excel(
                    headers,
                    rows,
                    filename=f"inbox_crm_{int(time.time())}.xlsx",
                    sheet_name="Inbox",
                )
            )
        if "pdf" in formats and kind == "inbox_crm":
            lines = [f"Inbox CRM · {len(rows)} rows", ""]
            for r in rows[:60]:
                lines.append(f"#{r[0]} [{r[2]}|{r[3]}] {r[5]} :: {r[8][:100]}")
            files.append(write_pdf("Inbox CRM", lines, filename=f"inbox_crm_{int(time.time())}.pdf"))

    if kind in ("users_crm", "full_pack"):
        from auth_api import db_exec

        try:
            users = db_exec(
                "SELECT email, name, user_id, verified, address FROM users ORDER BY email LIMIT 500",
                (),
                fetch="all",
            ) or []
        except Exception:
            users = []
        headers = ["email", "name", "user_id", "verified", "has_address", "mod_status", "warnings", "note"]
        rows = []
        for urow in users:
            email = (urow.get("email") or "").strip().lower()
            mod = creator_moderation.get_user(email)
            rows.append(
                [
                    email,
                    urow.get("name") or "",
                    urow.get("user_id") or "",
                    int(urow.get("verified") or 0),
                    1 if (urow.get("address") or "").strip() else 0,
                    mod.get("status") or "ok",
                    len(mod.get("warnings") or []),
                    (mod.get("note") or "")[:200],
                ]
            )
        if "xlsx" in formats or "csv" in formats:
            files.append(
                write_excel(
                    headers,
                    rows,
                    filename=f"users_crm_{int(time.time())}.xlsx",
                    sheet_name="Users",
                )
            )

    if kind in ("moderation", "full_pack"):
        pages = creator_moderation.all_pages()
        moderated = creator_moderation.list_moderated(300)
        if "pdf" in formats:
            lines = ["Page policies", ""]
            for p, pol in pages.items():
                lines.append(f"[{p}] enabled={pol.get('enabled')} msg={pol.get('message') or '-'}")
                if p == "markets":
                    lines.append("  blacklist=" + ", ".join(pol.get("blacklist") or [])[:200])
            lines.append("")
            lines.append("Moderated users")
            for m in moderated[:80]:
                lines.append(
                    f"{m.get('email')} status={m.get('status')} limits={m.get('limits')} note={m.get('note')}"
                )
            files.append(write_pdf("Moderation Report", lines, filename=f"moderation_{int(time.time())}.pdf"))
        if "xlsx" in formats or "csv" in formats:
            headers = ["email", "status", "note", "warnings", "limits_json"]
            rows = [
                [
                    m.get("email"),
                    m.get("status"),
                    m.get("note"),
                    len(m.get("warnings") or []),
                    json.dumps(m.get("limits") or {}, ensure_ascii=False),
                ]
                for m in moderated
            ]
            files.append(
                write_excel(
                    headers,
                    rows,
                    filename=f"moderation_{int(time.time())}.xlsx",
                    sheet_name="Moderation",
                )
            )

    if not files:
        raise HTTPException(400, "Unknown kind or no formats produced.")

    admin_store.add_log(
        message=f"export:{kind}",
        level="info",
        kind="creator_docs",
        meta={"by": user.get("email"), "kind": kind, "files": [f.get("filename") for f in files]},
    )
    return {"ok": True, "kind": kind, "files": files}


def _stamp_title() -> str:
    return time.strftime("%Y-%m-%d")


@router.get("/desk/files")
async def desk_list_files(user: Dict[str, Any] = Depends(require_creator)):
    from creator_docs import list_docs

    return {"ok": True, "files": list_docs(60)}


@router.get("/desk/files/{filename}")
async def desk_download_file(filename: str, user: Dict[str, Any] = Depends(require_creator)):
    from fastapi.responses import Response

    from creator_docs import read_doc

    try:
        path, data = read_doc(filename)
    except FileNotFoundError as exc:
        raise HTTPException(404, "File not found.") from exc
    ext = path.suffix.lower()
    media = {
        ".pdf": "application/pdf",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".csv": "text/csv; charset=utf-8",
        ".json": "application/json",
    }.get(ext, "application/octet-stream")
    return Response(
        content=data,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{path.name}"'},
    )


class InquiryStaffMsgIn(BaseModel):
    body: str = Field(..., min_length=1, max_length=4000)
    agent: str = "mira"


class InquiryMetaIn(BaseModel):
    pinned: Optional[bool] = None
    priority: Optional[int] = None
    assigned_agent: Optional[str] = None
    display_name: Optional[str] = None


class InquiryAiIn(BaseModel):
    agent: str = "mira"
    send: bool = False  # False = draft only; True = post as staff reply


@router.get("/inquiries")
async def creator_inquiries(status: str = "open", user: Dict[str, Any] = Depends(require_creator)):
    from support_api import _db_exec, _public_ticket, ensure_support_tables

    ensure_support_tables()
    st = (status or "open").strip().lower()
    if st in ("all", "*"):
        rows = _db_exec(
            "SELECT * FROM support_tickets ORDER BY created_at DESC LIMIT 150",
            (),
            fetch="all",
        ) or []
    else:
        rows = _db_exec(
            "SELECT * FROM support_tickets WHERE "
            "(status IS NULL OR status = '' OR lower(status) = ?) "
            "ORDER BY created_at DESC LIMIT 150",
            (st,),
            fetch="all",
        ) or []
    items = [_public_ticket(r, include_messages=False) for r in rows]
    # pinned first → priority 1..5 → newest activity
    items = sorted(
        items,
        key=lambda it: (
            0 if it.get("pinned") else 1,
            int(it.get("priority") or 3),
            str(it.get("updated_at") or ""),
        ),
    )
    # reverse only the time within groups: re-sort with updated DESC as third key via reverse=True on full list won't work
    # Do explicit: pin, priority, then -updated
    items = sorted(
        items,
        key=lambda it: (
            0 if it.get("pinned") else 1,
            int(it.get("priority") or 3),
            str(it.get("updated_at") or "0"),
        ),
        reverse=False,
    )
    by_group: Dict[tuple, List[Dict[str, Any]]] = {}
    for it in items:
        g = (0 if it.get("pinned") else 1, int(it.get("priority") or 3))
        by_group.setdefault(g, []).append(it)
    ordered: List[Dict[str, Any]] = []
    for g in sorted(by_group.keys()):
        ordered.extend(
            sorted(by_group[g], key=lambda x: str(x.get("updated_at") or ""), reverse=True)
        )
    unread = sum(1 for it in ordered if int(it.get("unread_staff") or 0) > 0)
    return {"ok": True, "items": ordered, "unread": unread}


@router.get("/inquiries/{ticket_id}")
async def creator_inquiry_get(ticket_id: str, user: Dict[str, Any] = Depends(require_creator)):
    from support_api import _db_exec, _public_ticket, _ticket_row, _utc_now, ensure_support_tables

    ensure_support_tables()
    ticket = _ticket_row(ticket_id)
    if not ticket:
        raise HTTPException(404, "Inquiry not found.")
    # Opening marks read for staff
    _db_exec(
        "UPDATE support_tickets SET unread_staff = 0 WHERE id = ?",
        (ticket_id,),
    )
    ticket = _ticket_row(ticket_id) or ticket
    return {"ok": True, "ticket": _public_ticket(ticket, include_messages=True), "read_at": _utc_now()}


@router.post("/inquiries/{ticket_id}/meta")
async def creator_inquiry_meta(
    ticket_id: str,
    body: InquiryMetaIn,
    user: Dict[str, Any] = Depends(require_creator),
):
    from support_api import _db_exec, _public_ticket, _ticket_row, _utc_now, ensure_support_tables

    ensure_support_tables()
    ticket = _ticket_row(ticket_id)
    if not ticket:
        raise HTTPException(404, "Inquiry not found.")
    pinned = ticket.get("pinned") or 0
    priority = ticket.get("priority") if ticket.get("priority") is not None else 3
    agent = ticket.get("assigned_agent") or ""
    dname = ticket.get("display_name") or ticket.get("name") or ""
    if body.pinned is not None:
        pinned = 1 if body.pinned else 0
    if body.priority is not None:
        priority = max(1, min(5, int(body.priority)))
    if body.assigned_agent is not None:
        agent = (body.assigned_agent or "").strip().lower()[:32]
    if body.display_name is not None:
        dname = (body.display_name or "").strip()[:120]
    _db_exec(
        "UPDATE support_tickets SET pinned=?, priority=?, assigned_agent=?, display_name=?, updated_at=? WHERE id=?",
        (pinned, priority, agent, dname, _utc_now(), ticket_id),
    )
    admin_store.add_log(
        message=f"inquiry-meta:{ticket_id}",
        level="info",
        kind="inquiry_meta",
        meta={
            "ticket_id": ticket_id,
            "pinned": pinned,
            "priority": priority,
            "assigned_agent": agent,
            "by": user.get("email"),
        },
    )
    return {"ok": True, "ticket": _public_ticket(_ticket_row(ticket_id) or ticket, include_messages=False)}


@router.post("/inquiries/{ticket_id}/messages")
async def creator_inquiry_reply(
    ticket_id: str,
    body: InquiryStaffMsgIn,
    user: Dict[str, Any] = Depends(require_creator),
):
    from support_api import (
        _public_ticket,
        _ticket_row,
        ensure_support_tables,
        post_staff_message,
    )

    ensure_support_tables()
    ticket = _ticket_row(ticket_id)
    if not ticket:
        raise HTTPException(404, "Inquiry not found.")
    if (ticket.get("status") or "open").lower() == "closed":
        raise HTTPException(400, "Inquiry is closed.")
    agent = (body.agent or ticket.get("assigned_agent") or "mira").strip().lower()
    try:
        msg = await post_staff_message(
            ticket_id,
            body.body.strip(),
            meta={"by": user.get("email"), "agent": agent},
            notify_email=True,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    admin_store.add_log(
        message=body.body[:500],
        level="info",
        kind="inquiry_staff",
        meta={"ticket_id": ticket_id, "by": user.get("email"), "agent": agent},
    )
    return {
        "ok": True,
        "message": msg,
        "ticket": _public_ticket(_ticket_row(ticket_id) or ticket, include_messages=True),
    }


@router.post("/inquiries/{ticket_id}/ai")
async def creator_inquiry_ai(
    ticket_id: str,
    body: InquiryAiIn,
    user: Dict[str, Any] = Depends(require_creator),
):
    """Hand off to staff AI: draft a reply; optionally send into the ticket thread."""
    from creator_staff import get_staff, local_staff_reply
    from support_api import (
        _add_ticket_message,
        _db_exec,
        _public_ticket,
        _ticket_messages,
        _ticket_row,
        _utc_now,
        ensure_support_tables,
    )

    ensure_support_tables()
    ticket = _ticket_row(ticket_id)
    if not ticket:
        raise HTTPException(404, "Inquiry not found.")
    if (ticket.get("status") or "open").lower() == "closed":
        raise HTTPException(400, "Inquiry is closed.")

    staff = get_staff(body.agent or ticket.get("assigned_agent") or "mira")
    msgs = _ticket_messages(ticket_id, 40)
    thread_txt = "\n".join(
        f"{m.get('sender')}: {(m.get('body') or '')[:300]}" for m in msgs[-12:]
    )
    prompt = (
        f"Customer inquiry ticket {ticket_id}. "
        f"Name: {ticket.get('name') or ticket.get('display_name')} · "
        f"Email: {ticket.get('email')} · Category: {ticket.get('category')}.\n"
        f"Thread:\n{thread_txt}\n\n"
        "Write a short, friendly German support reply the founder can send. "
        "No markdown headings. Plain message body only."
    )
    draft = ""
    engine = "local_agent"
    try:
        from services.gemini_chat import generate_chat_reply

        draft, engine = await generate_chat_reply(
            message=f"{staff['system']}\n\n{prompt}",
            history=[],
            lang="de",
            mode="help",
            context={"creator_mode": True, "assistant": staff["id"]},
        )
    except Exception:
        draft = ""
        engine = "error"
    if not (draft or "").strip() or (engine or "").lower() == "error":
        draft = local_staff_reply(
            staff["id"],
            "Draft reply for customer ticket",
            f"Ticket {ticket_id}\n{thread_txt[:800]}",
        )
        # strip headings for sendable body
        lines = [
            ln
            for ln in draft.splitlines()
            if ln.strip() and not ln.strip().startswith("#") and not ln.strip().startswith("**Ask")
        ]
        draft = "\n".join(lines[:12]).strip() or (
            f"Hallo {ticket.get('name') or ''},\n\n"
            "danke für deine Nachricht — wir schauen uns das an und melden uns gleich.\n\n"
            "Viele Grüße\nsparlio. Support"
        )
        engine = "local_agent"

    # Assign agent on handoff
    _db_exec(
        "UPDATE support_tickets SET assigned_agent = ?, updated_at = ? WHERE id = ?",
        (staff["id"], _utc_now(), ticket_id),
    )

    sent = None
    if body.send:
        from support_api import post_staff_message

        sent = await post_staff_message(
            ticket_id,
            draft.strip(),
            meta={
                "by": user.get("email"),
                "agent": staff["id"],
                "ai": True,
                "engine": engine,
            },
            notify_email=True,
        )

    return {
        "ok": True,
        "draft": draft.strip(),
        "engine": engine,
        "sent": bool(sent),
        "message": sent,
        "staff": {"id": staff["id"], "name": staff["name"], "title": staff["title"]},
        "ticket": _public_ticket(_ticket_row(ticket_id) or ticket, include_messages=True),
    }


@router.post("/inquiries/{ticket_id}/close")
async def creator_inquiry_close(ticket_id: str, user: Dict[str, Any] = Depends(require_creator)):
    from support_api import (
        _add_ticket_message,
        _db_exec,
        _public_ticket,
        _ticket_row,
        _utc_now,
        ensure_support_tables,
    )

    ensure_support_tables()
    ticket = _ticket_row(ticket_id)
    if not ticket:
        raise HTTPException(404, "Inquiry not found.")
    now = _utc_now()
    _db_exec(
        "UPDATE support_tickets SET status='closed', closed_at=?, updated_at=?, unread_staff=0 WHERE id=?",
        (now, now, ticket_id),
    )
    _add_ticket_message(
        ticket_id,
        "system",
        "Anfrage vom Support geschlossen.",
        meta={"by": user.get("email")},
    )
    return {"ok": True, "ticket": _public_ticket(_ticket_row(ticket_id) or ticket, include_messages=True)}


@router.get("/runtime-policy")
async def runtime_policy(user: Optional[Dict[str, Any]] = Depends(optional_user)):
    """Public policy gates for the 4 surfaces; merges per-user limits when signed in."""
    from creator_moderation import creator_moderation

    email = (user.get("email") or "").strip().lower() if user else ""
    return {"ok": True, **creator_moderation.runtime_for(email or None)}
