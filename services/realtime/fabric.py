"""
RealtimeFabric — aggregates live *public* data for Sparlio shopping context.

Sources (all public, rate-limited, with Sparlio User-Agent):
  - OpenStreetMap Overpass → nearby grocery / specialty shops
  - Nominatim → reverse geocode label
  - Open-Meteo → weather (no API key)
  - Optional transit stop peek via public transit.rest style APIs

This module never attempts unauthorized access, credential theft, port scanning,
or scraping of private authenticated systems.
"""
from __future__ import annotations

import logging
import math
import time
from typing import Any, Dict, List, Optional

from services.http_pool import get_http_client
from services.realtime.cache import TtlCache

logger = logging.getLogger("sparlio.realtime")

UA = {
    "User-Agent": "sparlio-app/1.0 (realtime-public-data; https://sparlio-app-1.onrender.com)",
    "Accept": "application/json",
}

OVERPASS = "https://overpass-api.de/api/interpreter"
NOMINATIM_REV = "https://nominatim.openstreetmap.org/reverse"
OPEN_METEO = "https://api.open-meteo.com/v1/forecast"
BVG = "https://v6.bvg.transport.rest"


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


class RealtimeFabric:
    def __init__(self) -> None:
        self.cache = TtlCache()

    async def pulse(
        self,
        lat: float,
        lon: float,
        radius_m: int = 1200,
        include_transit: bool = True,
    ) -> Dict[str, Any]:
        """One aggregated live snapshot for a map pin (shops + weather + place + optional transit)."""
        key = f"pulse:{lat:.4f}:{lon:.4f}:{radius_m}:{int(include_transit)}"
        cached = self.cache.get(key)
        if cached:
            out = dict(cached)
            out["cache"] = "hit"
            return out

        t0 = time.perf_counter()
        place = await self.reverse_geocode(lat, lon)
        shops = await self.nearby_shops(lat, lon, radius_m=radius_m)
        weather = await self.weather(lat, lon)
        transit: Optional[Dict[str, Any]] = None
        if include_transit:
            transit = await self.nearby_transit(lat, lon)

        payload = {
            "ok": True,
            "source": "public_apis",
            "as_of": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "location": {"lat": lat, "lon": lon, "place": place},
            "shops": shops,
            "weather": weather,
            "transit": transit,
            "cache": "miss",
            "policy": {
                "authorized_public_data_only": True,
                "no_private_server_intrusion": True,
            },
        }
        self.cache.set(key, payload, ttl_sec=45.0)
        return payload

    async def reverse_geocode(self, lat: float, lon: float) -> Dict[str, Any]:
        key = f"rev:{lat:.4f}:{lon:.4f}"
        cached = self.cache.get(key)
        if cached:
            return cached
        client = get_http_client()
        try:
            res = await client.get(
                NOMINATIM_REV,
                params={"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 16},
                headers=UA,
            )
            if res.status_code != 200:
                return {"label": "", "error": f"nominatim_{res.status_code}"}
            data = res.json()
            out = {
                "label": data.get("display_name") or "",
                "name": data.get("name") or "",
                "city": (data.get("address") or {}).get("city")
                or (data.get("address") or {}).get("town")
                or (data.get("address") or {}).get("village")
                or "",
                "country_code": ((data.get("address") or {}).get("country_code") or "").upper(),
            }
            self.cache.set(key, out, ttl_sec=300.0)
            return out
        except Exception as exc:
            logger.warning("reverse_geocode failed: %s", exc)
            return {"label": "", "error": "nominatim_unavailable"}

    async def nearby_shops(
        self,
        lat: float,
        lon: float,
        radius_m: int = 1200,
        limit: int = 40,
    ) -> Dict[str, Any]:
        """Live OSM grocery / supermarket / specialty food shops near a point."""
        radius_m = max(200, min(5000, int(radius_m)))
        key = f"shops:{lat:.4f}:{lon:.4f}:{radius_m}"
        cached = self.cache.get(key)
        if cached:
            return cached

        # Overpass QL — public map data only
        query = f"""
        [out:json][timeout:25];
        (
          node["shop"~"supermarket|convenience|greengrocer|bakery|butcher|seafood|alcohol|beverages|organic|health_food|pasta|spices"](around:{radius_m},{lat},{lon});
          way["shop"~"supermarket|convenience|greengrocer|bakery|butcher|seafood|alcohol|beverages|organic|health_food|pasta|spices"](around:{radius_m},{lat},{lon});
        );
        out center tags {limit};
        """
        client = get_http_client()
        items: List[Dict[str, Any]] = []
        try:
            res = await client.post(
                OVERPASS,
                content=query.encode("utf-8"),
                headers={**UA, "Content-Type": "text/plain"},
            )
            if res.status_code == 200:
                elements = (res.json() or {}).get("elements") or []
                for el in elements:
                    tags = el.get("tags") or {}
                    elat = el.get("lat")
                    elon = el.get("lon")
                    if elat is None or elon is None:
                        center = el.get("center") or {}
                        elat, elon = center.get("lat"), center.get("lon")
                    if elat is None or elon is None:
                        continue
                    dist = _haversine_m(lat, lon, float(elat), float(elon))
                    items.append(
                        {
                            "id": f"{el.get('type')}/{el.get('id')}",
                            "name": tags.get("name") or tags.get("brand") or "Shop",
                            "shop": tags.get("shop") or "",
                            "brand": tags.get("brand") or "",
                            "lat": float(elat),
                            "lon": float(elon),
                            "distance_m": int(dist),
                            "opening_hours": tags.get("opening_hours") or "",
                            "website": tags.get("website") or tags.get("contact:website") or "",
                            "source": "openstreetmap",
                        }
                    )
                items.sort(key=lambda x: x["distance_m"])
                items = items[:limit]
            else:
                logger.warning("Overpass HTTP %s", res.status_code)
        except Exception as exc:
            logger.warning("nearby_shops failed: %s", exc)

        out = {
            "count": len(items),
            "radius_m": radius_m,
            "items": items,
            "provider": "openstreetmap_overpass",
        }
        self.cache.set(key, out, ttl_sec=90.0)
        return out

    async def weather(self, lat: float, lon: float) -> Dict[str, Any]:
        key = f"wx:{lat:.3f}:{lon:.3f}"
        cached = self.cache.get(key)
        if cached:
            return cached
        client = get_http_client()
        try:
            res = await client.get(
                OPEN_METEO,
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m,precipitation",
                    "timezone": "auto",
                },
                headers=UA,
            )
            if res.status_code != 200:
                return {"ok": False, "error": f"open_meteo_{res.status_code}"}
            cur = (res.json() or {}).get("current") or {}
            out = {
                "ok": True,
                "provider": "open-meteo",
                "temperature_c": cur.get("temperature_2m"),
                "humidity_pct": cur.get("relative_humidity_2m"),
                "weather_code": cur.get("weather_code"),
                "wind_kmh": cur.get("wind_speed_10m"),
                "precipitation_mm": cur.get("precipitation"),
                "time": cur.get("time"),
            }
            self.cache.set(key, out, ttl_sec=120.0)
            return out
        except Exception as exc:
            logger.warning("weather failed: %s", exc)
            return {"ok": False, "error": "open_meteo_unavailable"}

    async def nearby_transit(self, lat: float, lon: float) -> Dict[str, Any]:
        """Best-effort public transit stops (Berlin-centric API; fails soft elsewhere)."""
        key = f"tr:{lat:.4f}:{lon:.4f}"
        cached = self.cache.get(key)
        if cached:
            return cached
        client = get_http_client()
        stops: List[Dict[str, Any]] = []
        try:
            res = await client.get(
                f"{BVG}/locations/nearby",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "results": 8,
                    "distance": 1000,
                    "stops": True,
                    "poi": False,
                },
                headers=UA,
            )
            if res.status_code == 200:
                for row in res.json() or []:
                    loc = row.get("location") or {}
                    stops.append(
                        {
                            "name": row.get("name") or "",
                            "id": row.get("id") or "",
                            "lat": loc.get("latitude"),
                            "lon": loc.get("longitude"),
                            "distance": row.get("distance"),
                            "products": row.get("products") or {},
                        }
                    )
        except Exception as exc:
            logger.info("transit peek unavailable: %s", exc)

        out = {
            "ok": True,
            "provider": "bvg.transport.rest",
            "note": "Public transit peek; coverage strongest in Berlin/Brandenburg.",
            "stops": stops,
        }
        self.cache.set(key, out, ttl_sec=60.0)
        return out


realtime_fabric = RealtimeFabric()
