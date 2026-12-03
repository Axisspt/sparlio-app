import httpx
from fastapi import APIRouter, Query
from typing import Optional

router = APIRouter(prefix="/api/transit", tags=["transit"])

BVG_BASE = "https://v6.bvg.transport.rest"
VBB_BASE = "https://v6.vbb.transport.rest"
TRANSITOUS_BASE = "https://api.transitous.org/api"

# Representative Berlin store coordinates (used when GPS/address is active)
BERLIN_STORES = {
    "aldi": {"name": "Aldi Nord · Berlin", "lat": 52.5219, "lon": 13.4132},
    "lidl": {"name": "Lidl · Berlin", "lat": 52.5170, "lon": 13.3889},
    "rewe": {"name": "REWE · Berlin", "lat": 52.5065, "lon": 13.3324},
    "edeka": {"name": "EDEKA · Berlin", "lat": 52.5326, "lon": 13.3846},
}

def match_store_coords(store_name: str):
    low = store_name.lower()
    for key, val in BERLIN_STORES.items():
        if key in low:
            return val
    return {"name": store_name, "lat": 52.5200, "lon": 13.4050}

async def resolve_origin(client: httpx.AsyncClient, origin_text: str, lat: Optional[float], lon: Optional[float]):
    if lat is not None and lon is not None:
        return {"latitude": lat, "longitude": lon, "address": origin_text or "Mein Standort"}
    q = (origin_text or "Berlin Alexanderplatz").strip()
    if "berlin" not in q.lower():
        q = f"{q}, Berlin"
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
    return {"latitude": 52.5219, "longitude": 13.4132, "address": "Berlin Alexanderplatz"}

@router.get("/advice")
async def get_live_transit_advice(
    store: str = Query(..., description="Supermarket name"),
    origin: str = Query("Berlin", description="User address or district"),
    lat: Optional[float] = Query(None),
    lon: Optional[float] = Query(None),
    lang: str = Query("de"),
):
    dest = match_store_coords(store)

    async with httpx.AsyncClient(timeout=8.0) as client:
        orig = await resolve_origin(client, origin, lat, lon)

        # 1. Try live BVG / VBB journey planner for real S-Bahn, U-Bahn, Bus, Tram, RB/RE legs
        for provider_name, base in (("BVG Live", BVG_BASE), ("VBB Live", VBB_BASE)):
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

    return {"source": "estimate", "walk_only": False, "minutes": 12, "lines": [], "first_stop": "", "nearby_stop": "", "next_departure": "", "delay_min": 0}
