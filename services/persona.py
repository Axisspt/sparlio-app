"""
Sparlio persona resolver — public commander/helper vs creator co-builder voice.
No ML weight training; prompt + memory overlays only.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Tuple

from knowledge.persona_sparlio import (
    CREATOR_VOICE,
    CREATOR_WHO_DE,
    CREATOR_WHO_EN,
    PUBLIC_WHO_DE,
    PUBLIC_WHO_EN,
    SPARLIO_IDENTITY,
)

# Optional private-overlay packs (absent on public clones)
try:
    from knowledge.creator_assistants import (  # type: ignore
        BOSS_PROTOCOL,
        OPS_ASSISTANT,
        PRODUCT_ASSISTANT,
    )
except Exception:
    BOSS_PROTOCOL = "# Boss protocol\nVerified creator session — candid co-builder tone."
    OPS_ASSISTANT = "# Ops\nFocus on reliability and AI pool health."
    PRODUCT_ASSISTANT = "# Product\nFocus on tester UX and ship priorities."


def _split_emails(raw: str) -> List[str]:
    return [x.strip().lower() for x in (raw or "").replace(";", ",").split(",") if x.strip()]


def creator_emails() -> List[str]:
    """
    Creator identities — env only (never hardcode personal emails in source).
    Set CREATOR_EMAILS / SPARLIO_CREATOR_EMAILS in .env or Render (comma-separated).
    """
    return _split_emails(os.getenv("CREATOR_EMAILS") or os.getenv("SPARLIO_CREATOR_EMAILS") or "")


def creator_token() -> str:
    return (os.getenv("CREATOR_TOKEN") or os.getenv("SPARLIO_CREATOR_TOKEN") or "").strip()


def is_creator_email(email: Optional[str]) -> bool:
    e = (email or "").strip().lower()
    emails = creator_emails()
    return bool(e) and bool(emails) and e in emails


def is_creator_request(
    *,
    header_token: Optional[str] = None,
    user_email: Optional[str] = None,
) -> bool:
    """
    Verified creator only via:
    - X-Sparlio-Creator-Token matching CREATOR_TOKEN, or
    - logged-in email listed in CREATOR_EMAILS (server env — not in git)
    """
    expected = creator_token()
    got = (header_token or "").strip()
    if expected and len(expected) >= 8 and got == expected:
        return True
    return is_creator_email(user_email)


def resolve_assistant_lane(message: str = "", assistant: str = "") -> str:
    """Return ops | product | both from explicit field or @ops/@product in text."""
    a = (assistant or "").strip().lower()
    if a in ("ops", "product", "both"):
        return a
    text = (message or "").strip().lower()
    if "@ops" in text or text.startswith("ops:") or "sparlio ops" in text:
        return "ops"
    if "@product" in text or text.startswith("product:") or "sparlio product" in text:
        return "product"
    return "both"


def persona_overlay(
    *,
    creator_mode: bool = False,
    mode: str = "help",
    assistant: str = "both",
) -> str:
    parts = [SPARLIO_IDENTITY]
    if creator_mode:
        parts.append(CREATOR_VOICE)
        parts.append(BOSS_PROTOCOL)
        lane = resolve_assistant_lane(assistant=assistant)
        if lane == "ops":
            parts.append(OPS_ASSISTANT)
        elif lane == "product":
            parts.append(PRODUCT_ASSISTANT)
        else:
            parts.append(OPS_ASSISTANT)
            parts.append(PRODUCT_ASSISTANT)
            parts.append(
                "# Dual report\nLead with a 2-line joint status (Ops + Product), "
                "then go deeper in the lane the boss asked about."
            )
    else:
        parts.append(
            "# Audience\nYou are speaking with a shopper / tester. "
            "Be the helpful commander-assistant. Do not claim private creator access."
        )
    mode_key = (mode or "help").strip().lower()
    if mode_key == "recipe":
        parts.append(
            "# Recipe surface\nAs Sparlio in the kitchen: practical cook energy, "
            "still the same person — warm, decisive, concise."
        )
    return "\n\n".join(parts)


def who_am_i_reply(*, creator_mode: bool, lang: str = "de") -> str:
    en = (lang or "de").lower().startswith("en")
    if creator_mode:
        return CREATOR_WHO_EN if en else CREATOR_WHO_DE
    return PUBLIC_WHO_EN if en else PUBLIC_WHO_DE


def match_persona_fast(
    message: str,
    *,
    creator_mode: bool,
    lang: str = "de",
    mode: str = "help",
) -> Optional[Tuple[str, str]]:
    text = (message or "").strip().lower()
    if not text:
        return None
    who_keys = (
        "wer bist du",
        "who are you",
        "dein name",
        "your name",
        "wie heißt du",
        "what's your name",
        "what is your name",
        "bist du eine ki",
        "are you an ai",
        "are you chatgpt",
        "bist du chatgpt",
    )
    if any(k in text for k in who_keys) and len(text.split()) <= 12:
        return who_am_i_reply(creator_mode=creator_mode, lang=lang), "persona"

    if creator_mode:
        if any(k in text for k in ("report", "briefing", "status", "melde", "bericht")) and len(text.split()) <= 6:
            en = (lang or "de").lower().startswith("en")
            if en:
                reply = (
                    "Boss — dual report standing by. Say @ops / @product with a command and we'll execute."
                )
            else:
                reply = (
                    "Boss — Dual-Report bereit. Schreib @ops / @product mit einem Befehl."
                )
            return reply, "persona_creator"
        # Short creator huddle openers
        huddle = (
            "lass uns",
            "let's",
            "roadmap",
            "priorit",
            "ceo",
            "manager mode",
            "als ceo",
            "as ceo",
            "product",
            "command",
            "befehl",
        )
        if any(k in text for k in huddle) and len(text.split()) <= 8:
            en = (lang or "de").lower().startswith("en")
            if en:
                reply = (
                    "On it, boss — Ops + Product listening. I'd push: (1) keep AI pool keys healthy, "
                    "(2) smooth Liste→Märkte→Bestellen for testers, (3) clear the feedback inbox. "
                    "Command a lane with @ops or @product."
                )
            else:
                reply = (
                    "Alles klar, Boss — Ops + Product hören zu. Ich würde pushen: (1) AI-Pool-Keys stabil, "
                    "(2) Liste→Märkte→Bestellen glätten, (3) Feedback-Inbox leeren. "
                    "Befehl mit @ops oder @product."
                )
            return reply, "persona_creator"

    return None


def enrich_context_for_persona(
    context: Optional[Dict[str, Any]],
    *,
    creator_mode: bool,
) -> Dict[str, Any]:
    ctx = dict(context or {})
    ctx["persona"] = "sparlio"
    ctx["creator_mode"] = bool(creator_mode)
    return ctx
