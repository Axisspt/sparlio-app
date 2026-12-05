"""Stripe webhook parse helpers — strict mode when configured for production."""
from __future__ import annotations

import json
import os
from typing import Any, Optional, Tuple

from fastapi import HTTPException


def webhook_strict() -> bool:
    if (os.getenv("STRIPE_WEBHOOK_STRICT") or "").strip().lower() in ("1", "true", "yes", "on"):
        return True
    # On Render, require secret when Stripe is configured
    if (os.getenv("RENDER") or os.getenv("RENDER_EXTERNAL_URL") or "").strip():
        return True
    return False


def parse_stripe_event(
    *,
    payload: bytes,
    signature: str,
    webhook_secret: str,
    stripe_secret: str,
) -> Tuple[Any, Optional[str]]:
    """
    Returns (event, event_id). Raises HTTPException on failure.
    """
    try:
        import stripe  # type: ignore
    except Exception as exc:
        raise HTTPException(status_code=500, detail="stripe package missing") from exc

    stripe.api_key = stripe_secret
    if webhook_secret:
        try:
            event = stripe.Webhook.construct_event(payload, signature, webhook_secret)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Webhook signature error: {exc}") from exc
    else:
        if webhook_strict():
            raise HTTPException(
                status_code=503,
                detail="STRIPE_WEBHOOK_SECRET is required in production.",
            )
        try:
            event = json.loads(payload.decode("utf-8"))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Webhook JSON error: {exc}") from exc

    if isinstance(event, dict):
        eid = event.get("id")
    else:
        eid = getattr(event, "id", None)
    return event, str(eid) if eid else None


def sandbox_pay_allowed() -> bool:
    flag = (os.getenv("SPARLIO_ALLOW_SANDBOX_PAY") or "").strip().lower()
    if flag in ("1", "true", "yes", "on"):
        return True
    if flag in ("0", "false", "no", "off"):
        return False
    # Default: allow sandbox only when not on Render
    return not bool((os.getenv("RENDER") or os.getenv("RENDER_EXTERNAL_URL") or "").strip())
