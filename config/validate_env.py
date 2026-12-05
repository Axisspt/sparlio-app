"""
Boot-time env warnings only — never exits (Render-safe).
"""
from __future__ import annotations

import logging
import os

logger = logging.getLogger("sparlio.env")


def warn_env() -> None:
    warnings = []
    render = bool((os.getenv("RENDER") or os.getenv("RENDER_EXTERNAL_URL") or "").strip())
    admin = (os.getenv("ADMIN_TOKEN") or "").strip()
    session = (os.getenv("SESSION_SECRET") or "").strip()
    public = (os.getenv("PUBLIC_BASE_URL") or "").strip()
    gemini = (os.getenv("GEMINI_API_KEY") or "").strip()
    any_ai = gemini or (os.getenv("GROQ_API_KEY") or "").strip() or (
        os.getenv("OPENROUTER_API_KEY") or ""
    ).strip()

    if render and not admin:
        warnings.append("ADMIN_TOKEN unset — /api/admin/* and gated metrics will 503/401")
    elif admin and len(admin) < 12:
        warnings.append("ADMIN_TOKEN looks short — use a longer random secret")

    if render and not session:
        warnings.append("SESSION_SECRET unset — auth may regenerate sessions unpredictably")
    elif session and len(session) < 24:
        warnings.append("SESSION_SECRET is short — prefer 32+ random chars")

    if render and not public and not (os.getenv("RENDER_EXTERNAL_URL") or "").strip():
        warnings.append("PUBLIC_BASE_URL unset — auth/email links may be wrong")

    if not any_ai:
        warnings.append("No AI provider keys — chat will use canned fallbacks")

    stripe_sk = (os.getenv("STRIPE_SECRET_KEY") or "").strip()
    stripe_wh = (os.getenv("STRIPE_WEBHOOK_SECRET") or "").strip()
    if stripe_sk and not stripe_wh and render:
        warnings.append("STRIPE_SECRET_KEY set without STRIPE_WEBHOOK_SECRET — webhooks will fail strict mode")

    for w in warnings:
        logger.warning("env: %s", w)
        print(f"WARNING (env): {w}")
