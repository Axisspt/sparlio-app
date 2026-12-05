"""
Additive edge/ops endpoints — do not replace existing /health or /api/chat.
"""
from __future__ import annotations

from fastapi import APIRouter

import ai_manager
from services.edge_metrics import metrics
from services.rate_limit import CHAT_LIMIT, CHAT_WINDOW_SEC

router = APIRouter(prefix="/api/edge", tags=["edge"])


@router.get("/capabilities")
async def edge_capabilities():
    """Discoverable high-end backend features (safe, no secrets)."""
    return {
        "status": "ok",
        "features": {
            "multi_provider_failover": True,
            "provider_cooldown_sec": 60,
            "shared_http_pool": True,
            "chat_rate_limit": {"limit": CHAT_LIMIT, "window_sec": CHAT_WINDOW_SEC},
            "request_id_headers": True,
            "ai_intelligence": True,
            "sse_chat_stream": True,
            "realtime_public_data_fabric": True,
        },
        "realtime_endpoints": [
            "/api/realtime/status",
            "/api/realtime/pulse",
            "/api/realtime/shops",
            "/api/realtime/weather",
        ],
        "providers": ai_manager.configured_slots(),
    }


@router.get("/metrics")
async def edge_metrics():
    """JSON metrics snapshot for dashboards / debugging under tester load."""
    snap = metrics.snapshot()
    return {
        "status": "ok",
        "metrics": snap,
        "providers": ai_manager.configured_slots(),
    }
