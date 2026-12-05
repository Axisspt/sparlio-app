"""
Simulated market data — stable, deterministic, cached 30 minutes.
Mirrors frontend chain factors; UI must not hardcode these values.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from .base import (
    AvailabilityQuote,
    DistanceInfo,
    Market,
    MarketDataProvider,
    OpeningHours,
    PriceQuote,
)
from .cache import TtlCache
from .units import detect_unit, normalize_key

CHAINS: Dict[str, Dict] = {
    "aldi": {"label": "Aldi", "factor": 0.86, "offer_rate": 0.26, "stock_bias": 0.12},
    "lidl": {"label": "Lidl", "factor": 0.89, "offer_rate": 0.28, "stock_bias": 0.10},
    "penny": {"label": "Penny", "factor": 0.90, "offer_rate": 0.22, "stock_bias": 0.08},
    "netto": {"label": "Netto", "factor": 0.90, "offer_rate": 0.20, "stock_bias": 0.08},
    "norma": {"label": "Norma", "factor": 0.87, "offer_rate": 0.18, "stock_bias": 0.06},
    "rewe": {"label": "REWE", "factor": 1.00, "offer_rate": 0.24, "stock_bias": 0.00},
    "edeka": {"label": "EDEKA", "factor": 1.07, "offer_rate": 0.19, "stock_bias": -0.04},
    "kaufland": {"label": "Kaufland", "factor": 0.95, "offer_rate": 0.23, "stock_bias": 0.04},
    "default": {"label": "Markt", "factor": 1.03, "offer_rate": 0.12, "stock_bias": -0.06},
}

BASE_PRICES = {
    "milch": 1.19,
    "vollmilch": 1.29,
    "hafermilch": 1.49,
    "eier": 2.49,
    "butter": 2.29,
    "kase": 1.79,
    "joghurt": 0.89,
    "brot": 1.59,
    "apfel": 2.49,
    "bananen": 1.29,
    "tomaten": 2.19,
    "kartoffeln": 2.49,
    "zwiebeln": 1.19,
    "spaghetti": 0.79,
    "nudeln": 0.89,
    "reis": 1.99,
    "mehl": 0.89,
    "zucker": 1.09,
    "kaffee": 4.49,
    "wasser": 0.29,
    "hahnchen": 5.99,
    "hackfleisch": 4.49,
    "pizza": 2.49,
    "shampoo": 2.49,
    "milk": 1.19,
    "eggs": 2.49,
    "bread": 1.59,
    "cheese": 1.79,
    "onion": 1.19,
    "tomato": 2.19,
    "lamb": 7.99,
}

# Approx Berlin offsets (km → degrees) for chain ring around user
_NEARBY = [
    ("aldi", 0.35, 0.0020, 0.0010, True),
    ("lidl", 0.55, -0.0015, 0.0025, True),
    ("rewe", 0.80, 0.0030, -0.0010, True),
    ("penny", 1.10, -0.0025, -0.0020, True),
    ("netto", 1.35, 0.0010, 0.0035, False),  # often "closed" in sim for testing prefer-open
    ("edeka", 1.60, -0.0035, 0.0015, True),
    ("kaufland", 1.85, 0.0040, 0.0020, True),
    ("norma", 2.40, -0.0040, -0.0030, True),  # >2 km — should be excluded by cheaper logic
]


def _hash_str(s: str) -> int:
    h = 0
    for ch in str(s or ""):
        h = (h * 31 + ord(ch)) % 1000003
    return h


def _round2(n: float) -> float:
    return round(float(n) * 100) / 100


def detect_chain_key(blob: str) -> str:
    b = (blob or "").lower()
    for key in ("aldi", "lidl", "penny", "netto", "norma", "rewe", "edeka", "kaufland"):
        if key in b:
            return key
    return "default"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def walk_minutes(dist_km: float) -> int:
    # ~5 km/h walking
    return max(1, int(round(float(dist_km) * 12)))


def _base_price(item: str) -> float:
    key = normalize_key(item)
    for token, price in BASE_PRICES.items():
        if token in key or (key and token.startswith(key.split(" ")[0])):
            return price
    h = _hash_str(key)
    return _round2(0.79 + (h % 570) / 100)


def _origin_from_address(address: str, lat: Optional[float], lon: Optional[float]) -> Tuple[float, float]:
    if lat is not None and lon is not None:
        return float(lat), float(lon)
    h = _hash_str(address or "berlin")
    # Stable pseudo-coords around Berlin
    base_lat = 52.52 + ((h % 200) - 100) / 10000
    base_lon = 13.40 + (((h // 200) % 200) - 100) / 10000
    return base_lat, base_lon


class SimulatedProvider(MarketDataProvider):
    def __init__(self, cache_ttl: int = 1800):
        self._cache = TtlCache(cache_ttl)
        self._boot = datetime.now(timezone.utc)

    @property
    def data_source(self) -> str:
        return "simulated"

    def updated_at(self) -> str:
        return self._boot.isoformat()

    def get_price(self, item: str, market: Market) -> PriceQuote:
        cache_key = ("price", normalize_key(item), market.id)
        hit = self._cache.get(cache_key)
        if hit is not None:
            return hit

        chain_key = detect_chain_key(market.chain or market.name)
        chain = CHAINS.get(chain_key, CHAINS["default"])
        unit = detect_unit(item) or "stk"
        h = _hash_str(f"{normalize_key(item)}|{chain_key}|{market.id}")
        base = _base_price(item)
        store_jitter = 1 + (((h % 17) - 8) / 100)
        chain_jitter = 1 + (((_hash_str(chain_key + normalize_key(item)) % 11) - 5) / 100)
        list_price = _round2(base * chain["factor"] * store_jitter * chain_jitter)
        list_price = max(0.29, list_price)
        on_offer = ((h % 100) / 100) < chain["offer_rate"]
        discount = (10 + (h % 16)) if on_offer else 0
        price = _round2(list_price * (1 - discount / 100)) if on_offer else list_price
        quote = PriceQuote(
            price=price,
            unit=unit,
            list_price=list_price,
            on_offer=on_offer,
            estimated=True,
        )
        return self._cache.set(cache_key, quote)

    def get_availability(self, item: str, market: Market) -> AvailabilityQuote:
        cache_key = ("avail", normalize_key(item), market.id)
        hit = self._cache.get(cache_key)
        if hit is not None:
            return hit

        chain_key = detect_chain_key(market.chain or market.name)
        chain = CHAINS.get(chain_key, CHAINS["default"])
        h = _hash_str(f"{normalize_key(item)}|{chain_key}|{market.id}|stock")
        roll = (h % 1000) / 1000
        none_cut = 0.18 - chain["stock_bias"]
        low_cut = 0.38 - chain["stock_bias"] * 0.5
        if roll < max(0.06, none_cut):
            status = "none"
        elif roll < max(0.2, low_cut):
            status = "low"
        else:
            status = "available"
        quote = AvailabilityQuote(status=status, estimated=True)
        return self._cache.set(cache_key, quote)

    def get_opening_hours(self, market: Market, at: Optional[datetime] = None) -> OpeningHours:
        cache_key = ("hours", market.id)
        hit = self._cache.get(cache_key)
        if hit is not None:
            # Re-evaluate open/closed relative to `at` using cached schedule flag
            forced = hit
            now = at or datetime.now(timezone.utc)
            if forced.get("force_closed"):
                return OpeningHours(is_open=False, label="Geschlossen", schedule=forced.get("schedule"))
            # Mo–Sa 07–21 style
            local = now.astimezone() if now.tzinfo else now
            wd = local.weekday()  # 0=Mon
            hour = local.hour
            is_open = wd < 6 and 7 <= hour < 21
            return OpeningHours(
                is_open=is_open,
                label="Geöffnet" if is_open else "Geschlossen",
                schedule=forced.get("schedule", "Mo–Sa 07–21"),
            )

        # Seed: Netto often closed in sim ring for prefer-open tests
        force_closed = "netto" in (market.chain or market.name or "").lower() and "sim-closed" in market.id
        meta = {
            "force_closed": force_closed,
            "schedule": "Geschlossen (simuliert)" if force_closed else "Mo–Sa 07–21",
        }
        self._cache.set(cache_key, meta)
        return self.get_opening_hours(market, at)

    def get_distance(self, from_lat: float, from_lon: float, market: Market) -> DistanceInfo:
        d = haversine_km(from_lat, from_lon, market.lat, market.lon)
        return DistanceInfo(dist_km=_round2(d), walk_min=walk_minutes(d))

    def list_nearby_markets(
        self,
        address: str,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        radius_km: float = 5.0,
    ) -> List[Market]:
        cache_key = ("markets", address or "", round(lat or 0, 4), round(lon or 0, 4), radius_km)
        hit = self._cache.get(cache_key)
        if hit is not None:
            return hit

        olat, olon = _origin_from_address(address, lat, lon)
        markets: List[Market] = []
        for chain_key, approx_km, dlat, dlon, _openish in _NEARBY:
            mlat = olat + dlat
            mlon = olon + dlon
            dist = haversine_km(olat, olon, mlat, mlon)
            if dist > radius_km + 0.05:
                # still include so caller can filter 2 km for cheaper
                pass
            chain = CHAINS[chain_key]
            mid = f"sim-{chain_key}"
            if chain_key == "netto":
                mid = "sim-closed-netto"
            markets.append(
                Market(
                    id=mid,
                    name=chain["label"],
                    chain=chain_key,
                    lat=mlat,
                    lon=mlon,
                    dist_km=_round2(dist),
                )
            )
        return self._cache.set(cache_key, markets)
