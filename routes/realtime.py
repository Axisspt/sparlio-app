"""
Additive real-time public data API — does not replace existing market/transit routes.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from services.realtime import realtime_fabric

router = APIRouter(prefix="/api/realtime", tags=["realtime"])


@router.get("/status")
async def realtime_status():
    return {
        "status": "ok",
        "fabric": "sparlio-realtime",
        "sources": [
            "openstreetmap_overpass",
            "nominatim",
            "open-meteo",
            "bvg.transport.rest",
        ],
        "policy": {
            "public_apis_only": True,
            "no_unauthorized_server_access": True,
        },
    }


@router.get("/pulse")
async def realtime_pulse(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    radius_m: int = Query(1200, ge=200, le=5000),
    transit: bool = Query(True),
):
    """Live shopping-context snapshot: place + shops + weather (+ transit when available)."""
    try:
        return await realtime_fabric.pulse(
            lat, lon, radius_m=radius_m, include_transit=transit
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"realtime_unavailable: {exc}") from exc


@router.get("/shops")
async def realtime_shops(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    radius_m: int = Query(1200, ge=200, le=5000),
):
    return await realtime_fabric.nearby_shops(lat, lon, radius_m=radius_m)


@router.get("/weather")
async def realtime_weather(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
):
    return await realtime_fabric.weather(lat, lon)
