"""
Gate for creator/JARVIS desk — runtime only when secrets exist in env.
Clones without CREATOR_* env get 404s (features look absent).
"""
from __future__ import annotations

import hashlib
import os
from typing import Optional


def creator_features_enabled() -> bool:
    """True only when server has creator secrets configured."""
    emails = (os.getenv("CREATOR_EMAILS") or os.getenv("SPARLIO_CREATOR_EMAILS") or "").strip()
    token = (os.getenv("CREATOR_TOKEN") or os.getenv("SPARLIO_CREATOR_TOKEN") or "").strip()
    # Explicit kill switch
    flag = (os.getenv("CREATOR_DESK_ENABLED") or "").strip().lower()
    if flag in ("0", "false", "off", "no"):
        return False
    if flag in ("1", "true", "on", "yes"):
        return True
    return bool(emails) or (len(token) >= 8)


def desk_path() -> Optional[str]:
    """
    Private URL path for the desk UI.
    Set CREATOR_DESK_PATH on Render (e.g. /my-secret-ops).
    If unset but features enabled, derive a non-obvious path from secrets
    (so /creator is NOT a public entry point).
    """
    if not creator_features_enabled():
        return None
    blocked = {"/", "/creator", "/creator.html", "/admin", "/admin.html", "/api", "/help.html"}
    explicit = (os.getenv("CREATOR_DESK_PATH") or "").strip()
    if explicit:
        if not explicit.startswith("/"):
            explicit = "/" + explicit
        explicit = explicit.rstrip("/") or "/"
        if explicit not in blocked and not explicit.startswith("/api"):
            return explicit

    seed = (
        (os.getenv("CREATOR_TOKEN") or "")
        + "|"
        + (os.getenv("CREATOR_EMAILS") or os.getenv("SPARLIO_CREATOR_EMAILS") or "")
    )
    if not seed.strip("|"):
        return None
    h = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:14]
    return f"/ops-{h}"


def api_enabled() -> bool:
    return creator_features_enabled()
