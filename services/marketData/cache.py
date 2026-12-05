"""Simple TTL cache for provider results (default 30 minutes)."""
from __future__ import annotations

import time
from threading import Lock
from typing import Any, Hashable, Optional


class TtlCache:
    def __init__(self, ttl_seconds: int = 1800):
        self.ttl = max(1, int(ttl_seconds))
        self._store: dict[Hashable, tuple[float, Any]] = {}
        self._lock = Lock()

    def get(self, key: Hashable) -> Optional[Any]:
        with self._lock:
            hit = self._store.get(key)
            if not hit:
                return None
            expires, value = hit
            if time.time() > expires:
                self._store.pop(key, None)
                return None
            return value

    def set(self, key: Hashable, value: Any) -> Any:
        with self._lock:
            self._store[key] = (time.time() + self.ttl, value)
            return value

    def clear(self) -> None:
        with self._lock:
            self._store.clear()
