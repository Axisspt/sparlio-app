"""Tiny TTL cache for realtime public fetches."""
from __future__ import annotations

import time
from threading import Lock
from typing import Any, Dict, Optional, Tuple


class TtlCache:
    def __init__(self) -> None:
        self._lock = Lock()
        self._store: Dict[str, Tuple[float, Any]] = {}

    def get(self, key: str) -> Optional[Any]:
        now = time.time()
        with self._lock:
            hit = self._store.get(key)
            if not hit:
                return None
            exp, val = hit
            if exp < now:
                self._store.pop(key, None)
                return None
            return val

    def set(self, key: str, value: Any, ttl_sec: float) -> None:
        with self._lock:
            self._store[key] = (time.time() + max(1.0, ttl_sec), value)
