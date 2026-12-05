"""
JARVIS system board — programmed scans for the creator desk.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, List

from knowledge.creator_jarvis import JARVIS_FULL, JARVIS_NAME, capabilities_report

logger = logging.getLogger("sparlio.creator_jarvis")


def systems_scan() -> str:
    """Full JARVIS board without requiring an AI API."""
    lines = [
        f"{JARVIS_NAME} systems scan — {JARVIS_FULL}",
        f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}",
        "",
    ]

    # AI slots
    try:
        import ai_manager

        slots = ai_manager.configured_slots()
        active = [k for k, v in slots.items() if v]
        if active:
            lines.append(f"[GREEN] AI provider slots: {', '.join(active)}")
        else:
            lines.append(
                "[YELLOW] No AI API keys — free-form chat limited; "
                "inbox/send/report still fully operational."
            )
    except Exception as exc:
        lines.append(f"[YELLOW] AI slot check: {str(exc)[:100]}")

    # Edge metrics
    try:
        from services.edge_metrics import metrics

        snap = metrics.snapshot()
        lines.append(
            f"[INFO] Chat metrics — total={snap.get('chat_total', 0)}, "
            f"errors={snap.get('chat_errors', 0)}, "
            f"rate_limited={snap.get('chat_rate_limited', 0)}, "
            f"avg_ms={snap.get('chat_latency_ms_avg', 0)}"
        )
    except Exception:
        lines.append("[INFO] Metrics unavailable this process.")

    # Inbox
    try:
        from services.creator_inquiries import unified_inquiries

        items = unified_inquiries(80)
        open_n = sum(1 for x in items if (x.get("status") or "open") == "open")
        mail_n = sum(1 for x in items if x.get("can_reply"))
        lines.append(
            f"[INFO] Inbox — {len(items)} loaded, {open_n} open, {mail_n} email-replyable"
        )
        for r in items[:5]:
            who = r.get("email") or r.get("name") or "anon"
            lines.append(
                f"   · {r.get('id')} [{r.get('kind')}] {who}: "
                f"{str(r.get('message') or '')[:70]}"
            )
    except Exception as exc:
        lines.append(f"[YELLOW] Inbox: {str(exc)[:100]}")

    # Admin logs pulse
    try:
        from services.admin_store import admin_store

        logs = admin_store.list_logs(8)
        bad = [x for x in logs if (x.get("level") or "").lower() in ("error", "warn", "warning")]
        if bad:
            lines.append(f"[YELLOW] Recent warn/error logs: {len(bad)}")
            for row in bad[:3]:
                lines.append(f"   · [{row.get('kind')}] {str(row.get('message') or '')[:90]}")
        else:
            lines.append("[GREEN] No recent warn/error logs in admin store.")
    except Exception:
        lines.append("[INFO] Admin log store quiet/unavailable.")

    # Mail stack
    import os

    mail_ok = bool(
        (os.getenv("BREVO_API_KEY") or "").strip()
        or (os.getenv("RESEND_API_KEY") or "").strip()
    )
    if mail_ok:
        lines.append("[GREEN] Outbound email provider configured — formal replies can dispatch.")
    else:
        lines.append(
            "[YELLOW] No BREVO/RESEND key — send commands will attempt delivery but may console-only."
        )

    lines.extend(
        [
            "",
            "Ready for orders: show inbox · prioritize · draft <id> · send <id>: <answer> · help",
            f"{JARVIS_NAME} standing by, boss.",
        ]
    )
    return "\n".join(lines)


def prioritize_inquiries(limit: int = 15) -> str:
    from services.creator_inquiries import unified_inquiries

    items = unified_inquiries(80)
    open_items = [x for x in items if (x.get("status") or "open") != "replied"]

    def score(row: Dict[str, Any]) -> float:
        s = 0.0
        kind = (row.get("kind") or "").lower()
        if kind == "contact":
            s += 50
        if row.get("can_reply"):
            s += 20
        stars = row.get("stars")
        if isinstance(stars, int) and stars <= 2:
            s += 40 - stars * 5
        if kind in ("bug", "feedback"):
            s += 15
        if kind == "exit_survey":
            s += 25
        return s

    open_items.sort(key=score, reverse=True)
    top = open_items[: max(1, min(limit, 20))]
    if not top:
        return f"{JARVIS_NAME}: triage complete — nothing open in the queue, boss."

    lines = [f"{JARVIS_NAME} priority queue (highest first):", ""]
    for i, r in enumerate(top, 1):
        who = r.get("email") or r.get("name") or "anon"
        lines.append(
            f"{i}. score≈{int(score(r))} · {r.get('id')} · {who}\n"
            f"   [{r.get('kind')}] {str(r.get('message') or '')[:120]}"
        )
    lines.append("")
    lines.append("Suggest: draft <id>   then   send <id>: <edited answer>")
    return "\n".join(lines)


def draft_reply(inquiry_id: str, lang: str = "de") -> str:
    from services.creator_agent import _find_inquiry

    row = _find_inquiry(inquiry_id)
    if not row:
        return f"{JARVIS_NAME}: cannot draft — inquiry {inquiry_id} not found. Try: show inbox"

    name = (row.get("name") or "").strip() or (
        (row.get("email") or "there").split("@")[0]
    )
    msg = str(row.get("message") or "").strip()
    kind = (row.get("kind") or "message").lower()
    en = (lang or "de").lower().startswith("en")

    if en:
        body = (
            f"Thank you for your {kind}. We read your note carefully"
            + (f' ("{msg[:120]}…")' if len(msg) > 120 else (f' ("{msg}")' if msg else ""))
            + ". We're on it and will keep improving sparlio. for you."
        )
    else:
        body = (
            f"vielen Dank für deine Nachricht ({kind}). "
            f"Wir haben dein Anliegen gelesen"
            + (f' („{msg[:120]}…")' if len(msg) > 120 else (f' („{msg}")' if msg else ""))
            + " und arbeiten daran, sparlio. weiter zu verbessern."
        )

    lines = [
        f"{JARVIS_NAME} draft for {row.get('id')} → {row.get('email') or 'no-email'}:",
        "",
        body,
        "",
        f"To dispatch: send {row.get('id')}: {body}",
    ]
    if not row.get("can_reply"):
        lines.append("(Note: no contact email on file — draft only.)")
    return "\n".join(lines)


def jarvis_boot_message() -> str:
    return (
        f"{JARVIS_NAME} online — {JARVIS_FULL}.\n"
        "Good evening, boss. Creator Desk is isolated from the public UI.\n"
        "I monitor inquiries, dispatch formal emails, and report systems on command.\n\n"
        + systems_scan()
        + "\n\nSay help for the full capability list."
    )


def list_capabilities() -> str:
    return capabilities_report()
