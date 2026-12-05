"""
Fast local AI path — answers common Help/Rezept asks instantly (no provider RTT).
Falls through to ai_manager when no confident match.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, Optional, Tuple

from knowledge.fast_faq import match_faq
from knowledge.fast_recipe import match_recipe_fast
from services.persona import match_persona_fast

logger = logging.getLogger("sparlio.fast_ai")


def _looks_like_photo_or_long(message: str) -> bool:
    msg = message or ""
    if len(msg) > 900:
        return True
    if "data:image" in msg.lower() or "base64" in msg.lower():
        return True
    if re.search(r"\[image|foto|photo|attachment|anhang", msg, re.I):
        # Still allow short "schau mein foto" — but those need vision/LLM
        return len(msg) > 40
    return False


def try_fast_reply(
    message: str,
    *,
    mode: str = "help",
    lang: str = "de",
    context: Optional[Dict[str, Any]] = None,
) -> Optional[Tuple[str, str]]:
    """
    Returns (reply, engine) or None to continue to live providers.
    """
    msg = (message or "").strip()
    if not msg or _looks_like_photo_or_long(msg):
        return None

    mode_key = (mode or "help").strip().lower()
    ctx = context or {}
    creator_mode = bool(ctx.get("creator_mode"))
    try:
        persona_hit = match_persona_fast(
            msg, creator_mode=creator_mode, lang=lang, mode=mode_key
        )
        if persona_hit:
            logger.info("fast_ai persona engine=%s", persona_hit[1])
            return persona_hit

        if mode_key == "recipe":
            hit = match_recipe_fast(msg, lang=lang, context=context)
        else:
            hit = match_faq(msg, lang=lang)
            # If help user asks cooking-only, still give a short pointer (faq has rezept_ai_redirect)
            if not hit:
                hit = match_recipe_fast(msg, lang=lang, context=context)
                if hit and hit.get("intent") in ("staple", "swap"):
                    pass
                elif hit and hit.get("intent") not in ("app_redirect",):
                    hit = None
    except Exception as exc:
        logger.warning("fast_ai match failed: %s", exc)
        return None

    if not hit or not hit.get("reply"):
        return None
    engine = str(hit.get("engine") or "fast")
    logger.info("fast_ai hit intent=%s engine=%s", hit.get("intent"), engine)
    return str(hit["reply"]), engine
