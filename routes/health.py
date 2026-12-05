"""Health / readiness probes for cloud hosts and mobile clients."""
from __future__ import annotations

from fastapi import APIRouter

from config.settings import settings
from services.gemini_chat import gemini_configured

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    """Primary cloud health check (Render healthCheckPath)."""
    return {
        "ok": True,
        "service": "sparlio",
        "gemini_configured": gemini_configured(),
    }


@router.get("/api/health")
async def api_health():
    """Alias kept for older deploy configs."""
    return await health()
