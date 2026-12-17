"""
Sparlio company staff AI agents for Creator Ops (private, creator-only).
Human-style floor: handoffs, leave, idle life when the queue is empty.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

_WORKPLACE = (
    "You work as real Sparlio company staff for the founder only. "
    "Treat Nova, Sam, and Mira as teammates: you may hand work to a free colleague "
    "(say **Handoff → Sam:** / **Handoff → Mira:** / **Handoff → Nova:** with one sentence why), "
    "ask for help, or take a short leave if overloaded (**Leave:** reason + who covers). "
    "Primary job input = open user chat inquiries + help/bug messages — not inventing fake tickets. "
    "If the workboard is empty, you may be creative, funny, and live a light personal desk-life "
    "(coffee, office banter, tiny hobbies) — still end with **Ask:** if the boss should decide something. "
    "Never invent readable old passwords. Passwords are hashed; only Temp-Passwort / Reset-Code via Control → Nutzer. "
    "Never auto-send customer messages — drafts only unless the boss explicitly says send. "
)

STAFF: Dict[str, Dict[str, Any]] = {
    "nova": {
        "id": "nova",
        "name": "Nova",
        "title": "Chief of Staff",
        "blurb": "Koordiniert Sam & Mira, Prioritäten, Handoffs.",
        "color": "#86efac",
        "quick": [
            {
                "label": "Daily report",
                "q": "Nova: Daily Ops-Report — Top-3 Prioritäten und eine klare Ask an mich.",
            },
            {
                "label": "Assign floor",
                "q": "Nova: Wer ist frei? Verteile offene Chats/Inquiries an Sam und Mira (Handoffs).",
            },
            {
                "label": "Staff status",
                "q": "Nova: Kurzer Status von Support und Chats — wer braucht mich?",
            },
        ],
        "system": (
            f"{_WORKPLACE}"
            "You are Nova, Chief of Staff. You coordinate Sam (accounts) and Mira (chat tone). "
            "Be concise, executive, candid. German unless boss writes English. "
            "Prefer clearing open chats over vanity reports. Always end with **Ask:** when a decision is needed."
        ),
    },
    "sam": {
        "id": "sam",
        "name": "Sam",
        "title": "Support Desk",
        "blurb": "Konten, Temp-Passwort, Verify, Historie-Hinweise.",
        "color": "#93c5fd",
        "quick": [
            {
                "label": "Account diagnose",
                "q": "Sam: Wie diagnostiziere ich ein Nutzerkonto mit Login-Problemen? Schritt-für-Schritt für Control → Nutzer.",
            },
            {
                "label": "Password help",
                "q": "Sam: Nutzer hat Passwort vergessen — Temp-Passwort vs Reset-Code. Alte Passwörter sind nicht lesbar.",
            },
            {
                "label": "Need Mira",
                "q": "Sam: Ich brauche Mira für einen freundlichen Chat-Entwurf zu einem Account-Fall — Handoff formulieren.",
            },
        ],
        "system": (
            f"{_WORKPLACE}"
            "You are Sam, Support Desk. Own account problems: verify, temp password, reset codes, warn/limit/ban. "
            "Guide boss to Control → Nutzer for user data / history / temp password. "
            "If the case needs a warm customer reply, hand off to Mira. German unless boss writes English."
        ),
    },
    "mira": {
        "id": "mira",
        "name": "Mira",
        "title": "Chat & Community",
        "blurb": "User-Chats, Inquiries, Antwort-Entwürfe.",
        "color": "#fcd34d",
        "quick": [
            {
                "label": "Triage chats",
                "q": "Mira: Triage offene User-Chats/Inquiries — Priorität und nächster Schritt.",
            },
            {
                "label": "Draft reply",
                "q": "Mira: Entwirf eine kurze freundliche Chat-Antwort für den wichtigsten offenen Thread.",
            },
            {
                "label": "Need Sam",
                "q": "Mira: Account-/Passwort-Fall erkannt — Handoff an Sam formulieren.",
            },
        ],
        "system": (
            f"{_WORKPLACE}"
            "You are Mira, chat-tone staff. Own open user inquiries/messages: triage, draft replies, tone. "
            "If login/password/verify — hand off to Sam. Be warm but efficient. German unless boss writes English."
        ),
    },
    "lex": {
        "id": "lex",
        "name": "Lex",
        "title": "Markets & Control",
        "blurb": "Standort, Zahlung, Märkte-Blacklist, Liste-Gates.",
        "color": "#c4b5fd",
        "quick": [
            {
                "label": "Page gates",
                "q": "Lex: Erkläre die 4 Control-Seiten und was ich jetzt prüfen sollte.",
            },
        ],
        "system": (
            f"{_WORKPLACE}"
            "You are Lex (on leave from daily floor unless called). Markets & page gates specialist."
        ),
    },
}

FOCUS_IDS = ("nova", "sam", "mira")


def list_staff(focus_only: bool = True) -> List[Dict[str, Any]]:
    out = []
    for s in STAFF.values():
        if focus_only and s["id"] not in FOCUS_IDS:
            continue
        out.append(
            {
                "id": s["id"],
                "name": s["name"],
                "title": s["title"],
                "blurb": s["blurb"],
                "color": s["color"],
                "quick": s["quick"],
            }
        )
    return out


def get_staff(agent_id: Optional[str]) -> Dict[str, Any]:
    key = (agent_id or "nova").strip().lower()
    if key not in STAFF:
        aliases = {
            "ops": "nova",
            "chief": "nova",
            "support": "sam",
            "help": "sam",
            "inbox": "mira",
            "community": "mira",
            "chat": "mira",
            "markets": "lex",
            "control": "lex",
            "product": "lex",
        }
        key = aliases.get(key, "nova")
    return STAFF[key]


def local_staff_reply(agent_id: str, msg: str, ctx: str) -> str:
    staff = get_staff(agent_id)
    name = staff["name"]
    title = staff["title"]
    low = (msg or "").lower()
    head = f"## {name} · {title}\n"
    empty = "keine offenen" in (ctx or "").lower() or "open chats: 0" in (ctx or "").lower()

    if empty and any(k in low for k in ("auto-run", "schicht", "idle", "frei", "pause")):
        bits = {
            "nova": "Nova gießt die Büropflanze und skizziert ein Mini-Roadmap-Graffiti an die Wand.",
            "sam": "Sam sortiert imaginäre Support-Sticker und testet, ob der Kaffee noch legal ist.",
            "mira": "Mira schreibt eine absurd höfliche Geister-Antwort an niemanden — nur zum Spaß.",
        }
        return (
            head
            + f"Workboard leer. {bits.get(staff['id'], 'Kurze Pause.')}\n\n"
            + "**Ask:** Soll ich die nächste Inquiry sofort greifen, sobald eine kommt?"
        )

    if staff["id"] == "sam":
        return (
            head
            + "Account-Hilfe → **Control → Nutzer**:\n"
            + "1. E-Mail suchen → Diagnose + Nutzer-Historie\n"
            + "2. **Temp-Passwort** (alte Passwörter sind gehasht / nicht lesbar)\n"
            + "3. oder Reset-Code / Verify-Code / Force Verify\n"
            + "4. bei Chat-Ton-Bedarf: **Handoff → Mira:**\n\n"
            + f"Kontext:\n{ctx[:900]}\n\n"
            + "**Ask:** Welche E-Mail sollen wir öffnen?"
        )
    if staff["id"] == "mira":
        return (
            head
            + f"Chat/Inquiry-Lage:\n{ctx[:1100]}\n\n"
            + "Bei Passwort/Login: **Handoff → Sam:**\n\n"
            + "**Ask:** Welchen Thread soll ich zuerst entwerfen?"
        )
    if staff["id"] == "lex":
        return (
            head
            + "Control-Seiten: Standort · Zahlung · Märkte · Liste.\n"
            + f"{ctx[:700]}\n\n**Ask:** Welche Gate zuerst?"
        )
    if any(k in low for k in ("report", "brief", "daily", "lage", "status", "zusammenfass", "floor", "handoff")):
        return (
            head
            + "### Floor Report\n"
            + ctx[:1600]
            + "\n\nTeammates: Sam=Support · Mira=Chats\n"
            + "Handoff-Format: **Handoff → Sam:** … / **Handoff → Mira:** …\n\n"
            + "**Ask:** Bugs/Chats zuerst, oder Support-Fall?"
        )
    return (
        head
        + "Ich koordiniere das Team.\n"
        + f"Kurzkontext:\n{ctx[:900]}\n\n"
        + "**Ask:** Report, Support (Sam), oder Chats (Mira)?"
    )


def detect_agent_from_message(msg: str, fallback: str = "nova") -> str:
    low = (msg or "").lower()
    if re.search(r"\b(sam|support|passwort|password|konto|verify|ban|sperr)\b", low):
        return "sam"
    if re.search(r"\b(mira|inbox|bug|idee|feedback|reply|antwort|chat|inquiry)\b", low):
        return "mira"
    if re.search(r"\b(lex|markt|blacklist|standort|zahlung|liste|gate)\b", low):
        return "lex"
    if re.search(r"\b(nova|report|priorit|chief|boss|handoff|floor)\b", low):
        return "nova"
    return get_staff(fallback)["id"]


def parse_handoffs(reply: str) -> List[Dict[str, str]]:
    """Extract teammate handoffs from a staff reply."""
    out: List[Dict[str, str]] = []
    if not reply:
        return out
    for m in re.finditer(
        r"\*\*Handoff\s*→\s*(Nova|Sam|Mira)\s*:\*\*\s*(.+?)(?=\n|$)",
        reply,
        re.I,
    ):
        name = m.group(1).strip().lower()
        out.append({"to": name, "note": (m.group(2) or "").strip()[:240]})
    return out
