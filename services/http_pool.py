"""
Shared async HTTP connection pool for outbound AI / API calls.
Reuses TLS connections under tester load instead of opening a new client per request.
"""
from __future__ import annotations

import logging
from typing import Optional

import httpx

logger = logging.getLogger("sparlio.http_pool")

_client: Optional[httpx.AsyncClient] = None


def get_http_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        # Default pool timeout kept moderate; AI calls override with a shorter per-request timeout.
        _client = httpx.AsyncClient(
            timeout=httpx.Timeout(28.0, connect=8.0),
            limits=httpx.Limits(
                max_connections=100,
                max_keepalive_connections=20,
                keepalive_expiry=30.0,
            ),
            http2=False,  # httpx http2 optional; keep portable on Render
            follow_redirects=True,
        )
        logger.info("HTTP connection pool ready")
    return _client


async def close_http_client() -> None:
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
        logger.info("HTTP connection pool closed")
    _client = None
