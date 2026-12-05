"""
RealProvider stub — plug in Apify / Open Prices / retailer APIs here.
Selected when MARKET_DATA_PROVIDER=real. Until implemented, raises clearly.
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from .base import (
    AvailabilityQuote,
    DistanceInfo,
    Market,
    MarketDataProvider,
    OpeningHours,
    PriceQuote,
)


class RealProvider(MarketDataProvider):
    """Replace method bodies with live integrations; keep the same signatures."""

    @property
    def data_source(self) -> str:
        return "real"

    def get_price(self, item: str, market: Market) -> PriceQuote:
        raise NotImplementedError(
            "RealProvider.get_price not configured — set MARKET_DATA_PROVIDER=simulated "
            "or implement services/marketData/real.py"
        )

    def get_availability(self, item: str, market: Market) -> AvailabilityQuote:
        raise NotImplementedError("RealProvider.get_availability not configured")

    def get_opening_hours(self, market: Market, at: Optional[datetime] = None) -> OpeningHours:
        raise NotImplementedError("RealProvider.get_opening_hours not configured")

    def get_distance(self, from_lat: float, from_lon: float, market: Market) -> DistanceInfo:
        raise NotImplementedError("RealProvider.get_distance not configured")

    def list_nearby_markets(
        self,
        address: str,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        radius_km: float = 2.0,
    ) -> List[Market]:
        raise NotImplementedError("RealProvider.list_nearby_markets not configured")
