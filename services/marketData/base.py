"""Provider interface for market prices, availability, hours and distance."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass
class PriceQuote:
    price: float
    unit: str  # kg | l | stk
    currency: str = "EUR"
    estimated: bool = True
    on_offer: bool = False
    list_price: Optional[float] = None


@dataclass
class AvailabilityQuote:
    status: str  # available | low | none
    estimated: bool = True


@dataclass
class OpeningHours:
    is_open: bool
    label: str = ""
    schedule: Optional[str] = None


@dataclass
class DistanceInfo:
    dist_km: float
    walk_min: int


@dataclass
class Market:
    id: str
    name: str
    chain: str
    lat: float
    lon: float
    dist_km: float = 0.0


@dataclass
class CheaperAlt:
    market_id: str
    market_name: str
    chain: str
    price: float
    unit: str
    diff: Optional[float]
    dist_km: float
    walk_min: int
    is_open: bool
    lat: float
    lon: float
    maps_url: str


@dataclass
class ItemCheaperResult:
    item: str
    unit: str
    chosen_price: Optional[float]
    chosen_status: str
    cheaper: Optional[CheaperAlt] = None


class MarketDataProvider(ABC):
    """ONE provider interface — SimulatedProvider or RealProvider."""

    @property
    @abstractmethod
    def data_source(self) -> str:
        """'simulated' or 'real'."""

    @abstractmethod
    def get_price(self, item: str, market: Market) -> PriceQuote:
        ...

    @abstractmethod
    def get_availability(self, item: str, market: Market) -> AvailabilityQuote:
        ...

    @abstractmethod
    def get_opening_hours(self, market: Market, at: Optional[datetime] = None) -> OpeningHours:
        ...

    @abstractmethod
    def get_distance(self, from_lat: float, from_lon: float, market: Market) -> DistanceInfo:
        ...

    @abstractmethod
    def list_nearby_markets(
        self,
        address: str,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        radius_km: float = 2.0,
    ) -> List[Market]:
        ...

    def updated_at(self) -> str:
        return datetime.now(timezone.utc).isoformat()
