import re
import httpx
from fastapi import APIRouter, Query, Request
from typing import Optional

from services.client_ip import client_ip
from services.rate_limit import public_write_limiter

router = APIRouter(prefix="/api/transit", tags=["transit"])

BVG_BASE = "https://v6.bvg.transport.rest"
VBB_BASE = "https://v6.vbb.transport.rest"
TRANSITOUS_BASE = "https://api.transitous.org/api"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
UA = {"User-Agent": "sparlio-app/1.0 (transit-advice)"}
ESTIMATE = {"source": "estimate", "walk_only": False, "minutes": 12, "lines": [], "first_stop": "", "nearby_stop": "", "next_departure": "", "delay_min": 0}

# Representative Berlin store coordinates — only used when the trip itself is in Berlin.
BERLIN_STORES = {
    "aldi": {"name": "Aldi Nord · Berlin", "lat": 52.5219, "lon": 13.4132},
    "lidl": {"name": "Lidl · Berlin", "lat": 52.5170, "lon": 13.3889},
    "rewe": {"name": "REWE · Berlin", "lat": 52.5065, "lon": 13.3324},
    "edeka": {"name": "EDEKA · Berlin", "lat": 52.5326, "lon": 13.3846},
}

def in_berlin_region(lat: Optional[float], lon: Optional[float]) -> bool:
    if lat is None or lon is None:
        return False
    return 52.3 <= lat <= 52.7 and 13.0 <= lon <= 13.8

def match_store_coords(store_name: str, origin_lat: Optional[float], origin_lon: Optional[float]):
    if not in_berlin_region(origin_lat, origin_lon):
        return None
    low = store_name.lower()
    for key, val in BERLIN_STORES.items():
        if key in low:
            return val
    return None

async def geocode(client: httpx.AsyncClient, query: str):
    q = (query or "").strip()
    if len(q) < 2:
        return None
    try:
        r = await client.get(NOMINATIM, params={"format": "json", "limit": 1, "q": q}, headers=UA)
        if r.status_code == 200:
            arr = r.json()
            if arr:
                return {"latitude": float(arr[0]["lat"]), "longitude": float(arr[0]["lon"]), "address": arr[0].get("display_name") or q}
    except Exception:
        return None
    return None

async def resolve_origin(client: httpx.AsyncClient, origin_text: str, lat: Optional[float], lon: Optional[float]):
    if lat is not None and lon is not None:
        return {"latitude": lat, "longitude": lon, "address": origin_text or "Mein Standort"}
    q = (origin_text or "").strip()
    if not q:
        return None
    hit = await geocode(client, q)
    if hit:
        return hit
    for base in (BVG_BASE, VBB_BASE):
        try:
            r = await client.get(f"{base}/locations", params={"query": q, "results": 1, "stops": True, "addresses": True, "poi": True})
            if r.status_code == 200:
                arr = r.json()
                if arr and arr[0].get("location"):
                    loc = arr[0]["location"]
                    return {"latitude": loc["latitude"], "longitude": loc["longitude"], "address": arr[0].get("name") or q}
        except Exception:
            continue
    return None

async def resolve_destination(client: httpx.AsyncClient, store: str, city: str, dest_lat: Optional[float], dest_lon: Optional[float], origin: dict):
    if dest_lat is not None and dest_lon is not None:
        return {"name": store, "lat": dest_lat, "lon": dest_lon}
    known = match_store_coords(store, origin.get("latitude"), origin.get("longitude"))
    if known:
        return known
    short = re.sub(r"\([^)]*\)", "", store.split("·")[0]).strip()
    query = short
    if city and city.lower() not in short.lower():
        query = f"{short}, {city}"
    hit = await geocode(client, query)
    if hit:
        return {"name": store, "lat": hit["latitude"], "lon": hit["longitude"]}
    return None

@router.get("/advice")
async def get_live_transit_advice(
    request: Request,
    store: str = Query(..., description="Supermarket name"),
    origin: str = Query("", description="User address, district, or city"),
    lat: Optional[float] = Query(None),
    lon: Optional[float] = Query(None),
    city: str = Query("", description="Active city for the selected location"),
    dest_lat: Optional[float] = Query(None),
    dest_lon: Optional[float] = Query(None),
    lang: str = Query("de"),
):
    allowed, _retry = public_write_limiter.allow("transit:" + client_ip(request))
    if not allowed:
        return ESTIMATE
    store = (store or "")[:120]
    origin = (origin or "")[:200]
    city = (city or "")[:120]
    async with httpx.AsyncClient(timeout=8.0) as client:
        orig = await resolve_origin(client, origin, lat, lon)
        if not orig:
            return ESTIMATE
        dest = await resolve_destination(client, store, city, dest_lat, dest_lon, orig)
        if not dest:
            return ESTIMATE

        use_bvg = in_berlin_region(orig["latitude"], orig["longitude"]) and in_berlin_region(dest["lat"], dest["lon"])

        # 1. Live BVG / VBB only when both ends are in the Berlin region.
        #    Everywhere else goes to Transitous so a Berlin coordinate is never substituted.
        providers = (("BVG Live", BVG_BASE), ("VBB Live", VBB_BASE)) if use_bvg else ()
        for provider_name, base in providers:
            try:
                params = {
                    "from.latitude": orig["latitude"],
                    "from.longitude": orig["longitude"],
                    "from.address": orig["address"],
                    "to.latitude": dest["lat"],
                    "to.longitude": dest["lon"],
                    "to.address": dest["name"],
                    "results": 1,
                    "startWithWalking": "true",
                    "language": "en" if lang == "en" else "de",
                }
                r = await client.get(f"{base}/journeys", params=params)
                if r.status_code == 200:
                    data = r.json()
                    journeys = data.get("journeys") or []
                    if journeys:
                        legs = journeys[0].get("legs") or []
                        transit_legs = [lg for lg in legs if lg.get("line")]
                        walk_only = len(transit_legs) == 0

                        # Total duration in minutes
                        dep_str = legs[0].get("departure") or legs[0].get("plannedDeparture")
                        arr_str = legs[-1].get("arrival") or legs[-1].get("plannedArrival")
                        mins = 10
                        if dep_str and arr_str:
                            from datetime import datetime
                            d0 = datetime.fromisoformat(dep_str)
                            d1 = datetime.fromisoformat(arr_str)
                            mins = max(2, int(round((d1 - d0).total_seconds() / 60)))

                        lines = []
                        first_stop = ""
                        next_dep_time = ""
                        delay_min = 0
                        for lg in transit_legs:
                            lname = (lg.get("line") or {}).get("name")
                            if lname and lname not in lines:
                                lines.append(lname)
                            if not first_stop:
                                first_stop = (lg.get("origin") or {}).get("name", "")
                                raw_dep = lg.get("departure") or lg.get("plannedDeparture") or ""
                                if "T" in raw_dep:
                                    next_dep_time = raw_dep.split("T")[1][:5]
                                if lg.get("delay"):
                                    delay_min = int(round(lg["delay"] / 60))

                        # Nearby departures at the store's closest stop
                        nearby_stop = first_stop
                        if not nearby_stop:
                            nr = await client.get(f"{base}/stops/nearby", params={"latitude": dest["lat"], "longitude": dest["lon"], "results": 1})
                            if nr.status_code == 200 and nr.json():
                                nearby_stop = nr.json()[0].get("name", "")

                        return {
                            "source": provider_name,
                            "walk_only": walk_only,
                            "minutes": mins,
                            "lines": lines[:3],
                            "first_stop": first_stop,
                            "nearby_stop": nearby_stop,
                            "next_departure": next_dep_time,
                            "delay_min": delay_min,
                        }
            except Exception:
                continue

        # 2. Fallback to Transitous (MOTIS 2 / DB & nationwide GTFS-RT)
        try:
            tr = await client.get(
                f"{TRANSITOUS_BASE}/v1/plan",
                params={
                    "fromPlace": f"{orig['latitude']},{orig['longitude']}",
                    "toPlace": f"{dest['lat']},{dest['lon']}",
                },
            )
            if tr.status_code == 200:
                itins = (tr.json().get("plan") or {}).get("itineraries") or []
                if itins:
                    it = itins[0]
                    mins = max(2, int(round((it.get("duration") or 600) / 60)))
                    lines = [
                        leg.get("routeShortName")
                        for leg in (it.get("legs") or [])
                        if leg.get("routeShortName")
                    ]
                    return {
                        "source": "DB / Transitous Live",
                        "walk_only": len(lines) == 0,
                        "minutes": mins,
                        "lines": list(dict.fromkeys(lines))[:3],
                        "first_stop": "",
                        "nearby_stop": "",
                        "next_departure": "",
                        "delay_min": 0,
                    }
        except Exception:
            pass

    return ESTIMATE
