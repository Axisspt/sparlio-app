"""Health / readiness probes for cloud hosts and mobile clients."""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter

import ai_manager
from services.admin_store import admin_store, admin_token_configured

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    """Primary cloud health check (Render healthCheckPath). Keep contract stable."""
    providers = ai_manager.configured_slots()
    configured = bool((os.getenv("GEMINI_API_KEY") or "").strip()) or ai_manager.gemini_configured()
    return {
        "status": "ok",
        "ok": True,
        "service": "sparlio",
        "gemini_configured": configured,
        "providers": providers,
    }


@router.get("/api/health")
async def api_health():
    """Alias kept for older deploy configs."""
    return await health()


@router.get("/ready")
@router.get("/api/ready")
async def ready():
    """
    Readiness probe — process is up AND core dependencies look usable.
    Does not fail solely because AI keys are missing (chat still degrades).
    """
    checks = {}
    # Admin store (sqlite or memory)
    try:
        stats = admin_store.stats()
        checks["admin_store"] = {
            "ok": True,
            "backend": stats.get("backend"),
        }
    except Exception as exc:
        checks["admin_store"] = {"ok": False, "error": str(exc)[:200]}

    # Optional auth sqlite presence (local) / DATABASE_URL hint
    db_url = (os.getenv("DATABASE_URL") or "").strip()
    auth_db = Path(__file__).resolve().parent.parent / "sparlio_auth.db"
    if db_url:
        checks["database"] = {"ok": True, "mode": "DATABASE_URL"}
    elif auth_db.exists():
        checks["database"] = {"ok": True, "mode": "local_sqlite"}
    else:
        checks["database"] = {"ok": True, "mode": "ephemeral_or_unset"}

    checks["admin_token"] = {"ok": True, "configured": admin_token_configured()}
    checks["session_secret"] = {
        "ok": True,
        "configured": bool((os.getenv("SESSION_SECRET") or "").strip()),
    }
    checks["ai_providers"] = {
        "ok": True,
        "configured": ai_manager.any_provider_configured(),
        "slots": ai_manager.configured_slots(),
    }

    hard_ok = all(bool(v.get("ok")) for v in checks.values() if isinstance(v, dict))
    return {
        "status": "ok" if hard_ok else "degraded",
        "ready": hard_ok,
        "ok": hard_ok,
        "checks": checks,
    }
