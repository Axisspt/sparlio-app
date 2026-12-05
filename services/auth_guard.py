"""Auth endpoint rate limits — additive 429 only; success JSON unchanged."""
from __future__ import annotations

from fastapi import HTTPException, Request

from services.client_ip import client_ip
from services.edge_metrics import metrics
from services.rate_limit import SlidingWindowLimiter, _env_int

signup_limiter = SlidingWindowLimiter(
    limit=_env_int("AUTH_SIGNUP_RATE_LIMIT", 8),
    window_sec=_env_int("AUTH_SIGNUP_RATE_WINDOW_SEC", 600),
)
login_limiter = SlidingWindowLimiter(
    limit=_env_int("AUTH_LOGIN_RATE_LIMIT", 20),
    window_sec=_env_int("AUTH_LOGIN_RATE_WINDOW_SEC", 300),
)
otp_limiter = SlidingWindowLimiter(
    limit=_env_int("AUTH_OTP_RATE_LIMIT", 15),
    window_sec=_env_int("AUTH_OTP_RATE_WINDOW_SEC", 600),
)
forgot_limiter = SlidingWindowLimiter(
    limit=_env_int("AUTH_FORGOT_RATE_LIMIT", 6),
    window_sec=_env_int("AUTH_FORGOT_RATE_WINDOW_SEC", 600),
)


def _deny(retry_after: int) -> None:
    metrics.incr("auth_rate_limited")
    raise HTTPException(
        status_code=429,
        detail="Too many auth attempts. Please wait a moment.",
        headers={"Retry-After": str(retry_after)},
    )


def enforce_signup(request: Request, email: str = "") -> None:
    key = client_ip(request) + ":" + (email or "").strip().lower()[:120]
    ok, retry = signup_limiter.allow("signup:" + key)
    if not ok:
        _deny(retry)


def enforce_login(request: Request, email: str = "") -> None:
    key = client_ip(request) + ":" + (email or "").strip().lower()[:120]
    ok, retry = login_limiter.allow("login:" + key)
    if not ok:
        _deny(retry)


def enforce_otp(request: Request, email: str = "") -> None:
    key = client_ip(request) + ":" + (email or "").strip().lower()[:120]
    ok, retry = otp_limiter.allow("otp:" + key)
    if not ok:
        _deny(retry)


def enforce_forgot(request: Request, email: str = "") -> None:
    key = client_ip(request) + ":" + (email or "").strip().lower()[:120]
    ok, retry = forgot_limiter.allow("forgot:" + key)
    if not ok:
        _deny(retry)
