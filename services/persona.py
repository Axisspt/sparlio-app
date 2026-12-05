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


def _split_emails(raw: str) -> List[str]:
    return [x.strip().lower() for x in (raw or "").replace(";", ",").split(",") if x.strip()]


def creator_emails() -> List[str]:
    return _split_emails(os.getenv("CREATOR_EMAILS") or os.getenv("SPARLIO_CREATOR_EMAILS") or "")


def creator_token() -> str:
    return (os.getenv("CREATOR_TOKEN") or os.getenv("SPARLIO_CREATOR_TOKEN") or "").strip()


def is_creator_request(
    *,
    header_token: Optional[str] = None,
    user_email: Optional[str] = None,
) -> bool:
    """
    Verified creator only via:
    - X-Sparlio-Creator-Token matching CREATOR_TOKEN, or
    - logged-in email listed in CREATOR_EMAILS
    """
    expected = creator_token()
    got = (header_token or "").strip()
    if expected and len(expected) >= 8 and got == expected:
        return True
    email = (user_email or "").strip().lower()
    if email and email in creator_emails():
        return True
    return False


def persona_overlay(*, creator_mode: bool = False, mode: str = "help") -> str:
    parts = [SPARLIO_IDENTITY]
    if creator_mode:
        parts.append(CREATOR_VOICE)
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
        )
        if any(k in text for k in huddle) and len(text.split()) <= 8:
            en = (lang or "de").lower().startswith("en")
            if en:
                reply = (
                    "On it — creator huddle mode. I'd push: (1) keep AI pool keys healthy, "
                    "(2) smooth Liste→Märkte→Bestellen for testers, (3) watch /admin feedback. "
                    "Which lane do you want to dive into?"
                )
            else:
                reply = (
                    "Alles klar — Creator-Huddle. Ich würde pushen: (1) AI-Pool-Keys stabil halten, "
                    "(2) Liste→Märkte→Bestellen für Tester glätten, (3) /admin-Feedback lesen. "
                    "Welche Spur zuerst?"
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
