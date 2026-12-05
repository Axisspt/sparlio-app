"""Health / readiness probes for cloud hosts and mobile clients."""
from __future__ import annotations

import os

from fastapi import APIRouter

import ai_manager

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    """Primary cloud health check (Render healthCheckPath)."""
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
