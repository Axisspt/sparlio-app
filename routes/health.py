"""Health / readiness probes for cloud hosts and mobile clients."""
from __future__ import annotations

import os

from fastapi import APIRouter

from services.gemini_chat import gemini_configured

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    """Primary cloud health check (Render healthCheckPath)."""
    configured = bool((os.getenv("GEMINI_API_KEY") or "").strip()) or gemini_configured()
    return {
        "status": "ok",
        "ok": True,  # kept for older probes / dashboards
        "service": "sparlio",
        "gemini_configured": configured,
    }


@router.get("/api/health")
async def api_health():
    """Alias kept for older deploy configs."""
    return await health()
