"""
Shared AI chat rate-limit helper — additive wrapper for any chat entrypoint.
"""
from __future__ import annotations

from typing import Tuple

from fastapi import HTTPException, Request

from services.client_ip import client_ip
from services.edge_metrics import metrics
from services.rate_limit import chat_limiter


def enforce_chat_rate_limit(request: Request, bucket: str = "chat") -> None:
    allowed, retry_after = chat_limiter.allow(f"{bucket}:" + client_ip(request))
    if allowed:
        return
    metrics.incr_rate_limited()
    raise HTTPException(
        status_code=429,
        detail="Too many AI requests. Please wait a moment.",
        headers={"Retry-After": str(retry_after)},
    )


def check_chat_rate_limit(request: Request, bucket: str = "chat") -> Tuple[bool, int]:
    return chat_limiter.allow(f"{bucket}:" + client_ip(request))
