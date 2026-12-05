"""
Additive security headers — does not change JSON bodies or CORS behavior.
"""
from __future__ import annotations

from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(self), microphone=(self), geolocation=(self)",
        )
        # Soft CSP for HTML only — report-only to avoid breaking inline scripts
        ctype = (response.headers.get("content-type") or "").lower()
        if "text/html" in ctype:
            response.headers.setdefault(
                "Content-Security-Policy-Report-Only",
                "default-src 'self' https: data: blob:; "
                "script-src 'self' 'unsafe-inline' 'unsafe-eval' https:; "
                "style-src 'self' 'unsafe-inline' https:; "
                "img-src 'self' data: https: blob:; "
                "connect-src 'self' https: wss:; "
                "frame-ancestors 'self'",
            )
        return response
