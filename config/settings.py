"""
Central environment / deployment settings.
Loads local .env via env_bootstrap; on Render/Railway only process env is used.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List

import env_bootstrap  # noqa: F401 — load .env before reading os.environ


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


def _env_bool(name: str, default: bool = False) -> bool:
    raw = _env(name, "1" if default else "0").lower()
    return raw in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    """Immutable snapshot of runtime config (safe to import anywhere)."""

    host: str = "0.0.0.0"
    port: int = 8765
    app_name: str = "Sparlio"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_api_key: str = ""

    # Empty public_api_base → same-origin relative fetches in the browser
    public_api_base: str = ""
    public_base_url: str = ""

    cors_origins: List[str] = field(default_factory=lambda: ["*"])
    cors_allow_credentials: bool = False

    chat_history_limit: int = 12

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key)


def load_settings() -> Settings:
    port_raw = _env("PORT", "8765")
    try:
        port = int(port_raw)
    except ValueError:
        port = 8765

    cors_raw = _env("CORS_ORIGINS", "*")
    if cors_raw == "*" or not cors_raw:
        origins: List[str] = ["*"]
    else:
        origins = [o.strip() for o in cors_raw.split(",") if o.strip()]

    api_base = _env("SPARLIO_API_BASE") or _env("PUBLIC_API_BASE_URL")
    hist_raw = _env("CHAT_HISTORY_LIMIT", "12") or "12"
    try:
        hist_limit = max(4, min(24, int(hist_raw)))
    except ValueError:
        hist_limit = 12

    return Settings(
        host=_env("HOST", "0.0.0.0") or "0.0.0.0",
        port=port,
        app_name=_env("APP_NAME", "Sparlio") or "Sparlio",
        gemini_api_key=_env("GEMINI_API_KEY"),
        gemini_model=_env("GEMINI_MODEL", "gemini-3.5-flash-lite") or "gemini-3.5-flash-lite",
        groq_api_key=_env("GROQ_API_KEY"),
        public_api_base=api_base.rstrip("/"),
        public_base_url=_env("PUBLIC_BASE_URL").rstrip("/"),
        cors_origins=origins,
        cors_allow_credentials=_env_bool("CORS_ALLOW_CREDENTIALS", False),
        chat_history_limit=hist_limit,
    )


settings = load_settings()
