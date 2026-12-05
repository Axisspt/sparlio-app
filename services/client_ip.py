"""Shared client IP helper for rate limits (Render / proxy aware)."""
from __future__ import annotations

from fastapi import Request


def client_ip(request: Request) -> str:
    fwd = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if fwd:
        return fwd
    if request.client and request.client.host:
        return request.client.host
    return "anon"
