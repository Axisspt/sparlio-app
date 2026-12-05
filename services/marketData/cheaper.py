"""Cheaper-elsewhere business logic on top of MarketDataProvider."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

from .base import CheaperAlt, ItemCheaperResult, Market, MarketDataProvider
from .simulated import detect_chain_key, walk_minutes
from .units import detect_unit, parse_item_spec, units_comparable

MAX_DIST_KM = 2.0
PRICE_EPS = 0.001


def maps_directions_url(
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
    origin_address: str = "",
) -> str:
    """Universal Google Maps directions URL (works on iOS/Android/desktop)."""
    if origin_address:
        origin = quote(origin_address)
    else:
        origin = f"{origin_lat},{origin_lon}"
    dest = f"{dest_lat},{dest_lon}"
    return f"https://www.google.com/maps/dir/?api=1&origin={origin}&destination={dest}&travelmode=walking"


def resolve_chosen_market(
    provider: MarketDataProvider,
    markets: List[Market],
    chosen: Optional[str],
    chosen_lat: Optional[float] = None,
    chosen_lon: Optional[float] = None,
) -> Optional[Market]:
    if not markets:
        return None
    if chosen:
        key = chosen.lower().strip()
        for m in markets:
            if key in (m.id or "").lower() or key in (m.name or "").lower() or key in (m.chain or "").lower():
                if chosen_lat is not None and chosen_lon is not None:
                    return Market(
                        id=m.id,
                        name=m.name,
                        chain=m.chain,
                        lat=float(chosen_lat),
                        lon=float(chosen_lon),
                        dist_km=0.0,
                    )
                return m
        # Fabricate chosen from name if not in ring
        chain = detect_chain_key(chosen)
        return Market(
            id=f"chosen-{chain}",
            name=chosen.split("·")[0].strip() or chosen,
            chain=chain,
            lat=float(chosen_lat) if chosen_lat is not None else markets[0].lat,
            lon=float(chosen_lon) if chosen_lon is not None else markets[0].lon,
            dist_km=0.0,
        )
    return markets[0]


def _rank_key(alt: CheaperAlt) -> Tuple[int, float, float]:
    # Prefer open, then lower price, then closer
    return (0 if alt.is_open else 1, alt.price, alt.dist_km)


def find_cheaper_for_item(
    provider: MarketDataProvider,
    item_raw: str,
    chosen: Market,
    markets: List[Market],
    origin_lat: float,
    origin_lon: float,
    origin_address: str = "",
    at: Optional[datetime] = None,
) -> ItemCheaperResult:
    name, unit_hint = parse_item_spec(item_raw)
    unit = detect_unit(name, unit_hint)
    if not name:
        return ItemCheaperResult(item=name, unit="", chosen_price=None, chosen_status="none", cheaper=None)

    if unit is None:
        # Cannot compare units → nothing
        return ItemCheaperResult(item=name, unit="", chosen_price=None, chosen_status="none", cheaper=None)

    chosen_price_q = provider.get_price(name, chosen)
    chosen_avail = provider.get_availability(name, chosen)
    chosen_unit = chosen_price_q.unit or unit
    if not units_comparable(unit, chosen_unit):
        return ItemCheaperResult(
            item=name,
            unit=unit,
            chosen_price=chosen_price_q.price,
            chosen_status=chosen_avail.status,
            cheaper=None,
        )

    missing_here = chosen_avail.status == "none"
    here_price = float(chosen_price_q.price)

    candidates: List[CheaperAlt] = []
    for m in markets:
        if m.id == chosen.id:
            continue
        if (m.name or "").lower() == (chosen.name or "").lower() and m.chain == chosen.chain:
            continue

        dist = provider.get_distance(origin_lat, origin_lon, m)
        if dist.dist_km > MAX_DIST_KM + 1e-6:
            continue

        avail = provider.get_availability(name, m)
        if avail.status == "none":
            continue

        price_q = provider.get_price(name, m)
        if not units_comparable(unit, price_q.unit):
            continue

        price = float(price_q.price)
        if price <= 0:
            continue

        if missing_here:
            # Any available market with a price qualifies
            pass
        else:
            if not (price < here_price - PRICE_EPS):
                continue

        hours = provider.get_opening_hours(m, at)
        chain_label = m.name or m.chain
        diff = None if missing_here else round(here_price - price, 2)
        candidates.append(
            CheaperAlt(
                market_id=m.id,
                market_name=chain_label,
                chain=m.chain,
                price=price,
                unit=price_q.unit,
                diff=diff,
                dist_km=dist.dist_km,
                walk_min=dist.walk_min or walk_minutes(dist.dist_km),
                is_open=bool(hours.is_open),
                lat=m.lat,
                lon=m.lon,
                maps_url=maps_directions_url(
                    origin_lat, origin_lon, m.lat, m.lon, origin_address
                ),
            )
        )

    if not candidates:
        return ItemCheaperResult(
            item=name,
            unit=unit,
            chosen_price=None if missing_here else here_price,
            chosen_status=chosen_avail.status,
            cheaper=None,
        )

    best = sorted(candidates, key=_rank_key)[0]
    return ItemCheaperResult(
        item=name,
        unit=unit,
        chosen_price=None if missing_here else here_price,
        chosen_status=chosen_avail.status,
        cheaper=best,
    )


def find_cheaper_for_items(
    provider: MarketDataProvider,
    items: List[str],
    address: str,
    chosen: Optional[str] = None,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    chosen_lat: Optional[float] = None,
    chosen_lon: Optional[float] = None,
    at: Optional[datetime] = None,
) -> Dict[str, Any]:
    markets = provider.list_nearby_markets(address, lat=lat, lon=lon, radius_km=5.0)
    if not markets:
        return {
            "dataSource": provider.data_source,
            "updatedAt": provider.updated_at(),
            "items": {},
        }

    # Origin for distance / maps
    from .simulated import _origin_from_address

    olat, olon = _origin_from_address(address, lat, lon)
    chosen_m = resolve_chosen_market(provider, markets, chosen, chosen_lat, chosen_lon)
    if not chosen_m:
        chosen_m = markets[0]

    out: Dict[str, Any] = {}
    for raw in items:
        name = parse_item_spec(raw)[0]
        if not name:
            continue
        result = find_cheaper_for_item(
            provider,
            raw,
            chosen_m,
            markets,
            olat,
            olon,
            origin_address=address or "",
            at=at,
        )
        payload: Dict[str, Any] = {
            "item": result.item,
            "unit": result.unit,
            "chosenPrice": result.chosen_price,
            "chosenStatus": result.chosen_status,
            "cheaper": None,
        }
        if result.cheaper:
            c = result.cheaper
            payload["cheaper"] = {
                "market": c.market_name,
                "marketId": c.market_id,
                "chain": c.chain,
                "price": c.price,
                "unit": c.unit,
                "diff": c.diff,
                "distKm": c.dist_km,
                "walkMin": c.walk_min,
                "isOpen": c.is_open,
                "lat": c.lat,
                "lon": c.lon,
                "mapsUrl": c.maps_url,
            }
        out[result.item] = payload

    return {
        "dataSource": provider.data_source,
        "updatedAt": provider.updated_at(),
        "chosenMarket": {"id": chosen_m.id, "name": chosen_m.name, "chain": chosen_m.chain},
        "items": out,
    }
