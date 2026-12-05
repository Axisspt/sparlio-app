"""
GET /api/cheaper — cheapest alternative market within 2 km for list items.
"""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from services.marketData import find_cheaper_for_items, get_provider, get_provider_name
from services.marketData.config import reset_provider_cache

logger = logging.getLogger("sparlio.cheaper")
router = APIRouter(prefix="/api", tags=["cheaper"])

_EXEC = ThreadPoolExecutor(max_workers=4)
_TIMEOUT_SEC = 4.0


class CheaperBody(BaseModel):
    items: List[str] = Field(default_factory=list)
    address: str = ""
    chosen: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    chosenLat: Optional[float] = None
    chosenLon: Optional[float] = None


def _parse_items(items: Optional[str], items_list: Optional[List[str]]) -> List[str]:
    out: List[str] = []
    if items_list:
        out.extend([str(x).strip() for x in items_list if str(x).strip()])
    if items:
        for part in items.split(","):
            p = part.strip()
            if p:
                out.append(p)
    # de-dupe preserve order
    seen = set()
    uniq = []
    for n in out:
        k = n.lower()
        if k in seen:
            continue
        seen.add(k)
        uniq.append(n)
    return uniq


def _run_cheaper(**kwargs):
    provider = get_provider()
    return find_cheaper_for_items(provider, **kwargs)


@router.get("/cheaper")
async def cheaper_get(
    items: str = Query("", description="Comma-separated item names (optional |unit)"),
    address: str = Query("", description="User address / location label"),
    chosen: Optional[str] = Query(None, description="Chosen market name"),
    lat: Optional[float] = Query(None),
    lon: Optional[float] = Query(None),
    chosenLat: Optional[float] = Query(None),
    chosenLon: Optional[float] = Query(None),
):
    names = _parse_items(items, None)
    if not names:
        raise HTTPException(status_code=400, detail="items required")
    if len(names) > 80:
        raise HTTPException(status_code=400, detail="too many items (max 80)")
    if lat is not None and not (-90 <= lat <= 90):
        raise HTTPException(status_code=400, detail="invalid lat")
    if lon is not None and not (-180 <= lon <= 180):
        raise HTTPException(status_code=400, detail="invalid lon")

    try:
        fut = _EXEC.submit(
            _run_cheaper,
            items=names,
            address=address or "Berlin",
            chosen=chosen,
            lat=lat,
            lon=lon,
            chosen_lat=chosenLat,
            chosen_lon=chosenLon,
        )
        result = fut.result(timeout=_TIMEOUT_SEC)
        return JSONResponse(result)
    except FuturesTimeout:
        logger.warning("cheaper timeout provider=%s", get_provider_name())
        return JSONResponse(
            {
                "dataSource": get_provider_name(),
                "updatedAt": None,
                "error": "timeout",
                "items": {},
            },
            status_code=504,
        )
    except NotImplementedError as e:
        logger.error("cheaper provider not implemented: %s", e)
        return JSONResponse(
            {
                "dataSource": get_provider_name(),
                "updatedAt": None,
                "error": "provider_unavailable",
                "items": {},
            },
            status_code=503,
        )
    except Exception:
        logger.exception("cheaper failed")
        return JSONResponse(
            {
                "dataSource": get_provider_name(),
                "updatedAt": None,
                "error": "internal",
                "items": {},
            },
            status_code=500,
        )


@router.post("/cheaper")
async def cheaper_post(body: CheaperBody):
    names = _parse_items(None, body.items)
    if not names:
        raise HTTPException(status_code=400, detail="items required")
    if len(names) > 80:
        raise HTTPException(status_code=400, detail="too many items (max 80)")
    try:
        fut = _EXEC.submit(
            _run_cheaper,
            items=names,
            address=body.address or "Berlin",
            chosen=body.chosen,
            lat=body.lat,
            lon=body.lon,
            chosen_lat=body.chosenLat,
            chosen_lon=body.chosenLon,
        )
        result = fut.result(timeout=_TIMEOUT_SEC)
        return JSONResponse(result)
    except FuturesTimeout:
        return JSONResponse(
            {"dataSource": get_provider_name(), "updatedAt": None, "error": "timeout", "items": {}},
            status_code=504,
        )
    except Exception:
        logger.exception("cheaper POST failed")
        return JSONResponse(
            {"dataSource": get_provider_name(), "updatedAt": None, "error": "internal", "items": {}},
            status_code=500,
        )


@router.get("/cheaper/health")
async def cheaper_health():
    reset_provider_cache()
    p = get_provider()
    return {"ok": True, "dataSource": p.data_source, "provider": get_provider_name()}
