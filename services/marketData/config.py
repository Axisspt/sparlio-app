"""Provider selection. Set MARKET_DATA_PROVIDER=real to swap (RealProvider must be implemented)."""
from __future__ import annotations

import os
from functools import lru_cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .base import MarketDataProvider

PROVIDER_ENV = "MARKET_DATA_PROVIDER"
CACHE_TTL_SECONDS = int(os.getenv("MARKET_DATA_CACHE_TTL", "1800"))  # 30 minutes


def get_provider_name() -> str:
    name = (os.getenv(PROVIDER_ENV) or "simulated").strip().lower()
    if name not in ("simulated", "real"):
        name = "simulated"
    return name


@lru_cache(maxsize=1)
def get_provider() -> "MarketDataProvider":
    name = get_provider_name()
    if name == "real":
        from .real import RealProvider

        return RealProvider()
    from .simulated import SimulatedProvider

    return SimulatedProvider(cache_ttl=CACHE_TTL_SECONDS)


def reset_provider_cache() -> None:
    """For tests — clear lru_cache so a new env value is picked up."""
    get_provider.cache_clear()
