"""
Global request body size guard — additive 413; does not alter JSON contracts.
"""
from __future__ import annotations

import os
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


def _env_int(name: str, default: int) -> int:
    raw = (os.getenv(name) or "").strip()
    try:
        return max(1024, int(raw))
    except ValueError:
        return default


MAX_BODY = _env_int("SPARLIO_MAX_BODY_BYTES", 1_048_576)  # 1 MiB
MAX_UPLOAD = _env_int("SPARLIO_MAX_UPLOAD_BYTES", 6_291_456)  # 6 MiB


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path or ""
        limit = MAX_UPLOAD if path.startswith("/api/scan") else MAX_BODY
        cl = request.headers.get("content-length")
        if cl:
            try:
                if int(cl) > limit:
                    return JSONResponse(
                        status_code=413,
                        content={"detail": f"Request body too large (max {limit} bytes)."},
                    )
            except ValueError:
                pass
        return await call_next(request)
