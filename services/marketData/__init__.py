"""
Market data layer — swap SimulatedProvider ↔ RealProvider via MARKET_DATA_PROVIDER.
"""
from .config import get_provider_name, get_provider
from .base import MarketDataProvider, PriceQuote, AvailabilityQuote, OpeningHours, DistanceInfo
from .cheaper import find_cheaper_for_items

__all__ = [
    "get_provider_name",
    "get_provider",
    "MarketDataProvider",
    "PriceQuote",
    "AvailabilityQuote",
    "OpeningHours",
    "DistanceInfo",
    "find_cheaper_for_items",
]
