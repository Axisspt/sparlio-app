"""
In-memory sliding-window rate limiter for AI endpoints (edge protection).
No Redis required — works on single Render instances for 50–100 testers.
"""
from __future__ import annotations

import os
import time
from collections import defaultdict, deque
from threading import Lock
from typing import Deque, Dict, Tuple


def _env_int(name: str, default: int) -> int:
    raw = (os.getenv(name) or "").strip()
    try:
        return max(1, int(raw))
    except ValueError:
        return default


# Defaults sized for shared tester demos; override via env on Render if needed.
CHAT_LIMIT = _env_int("AI_CHAT_RATE_LIMIT", 30)  # requests
CHAT_WINDOW_SEC = _env_int("AI_CHAT_RATE_WINDOW_SEC", 60)
PUBLIC_WRITE_LIMIT = _env_int("PUBLIC_WRITE_RATE_LIMIT", 12)
PUBLIC_WRITE_WINDOW_SEC = _env_int("PUBLIC_WRITE_RATE_WINDOW_SEC", 60)
CLIENT_EVENT_LIMIT = _env_int("CLIENT_EVENT_RATE_LIMIT", 40)
CLIENT_EVENT_WINDOW_SEC = _env_int("CLIENT_EVENT_RATE_WINDOW_SEC", 60)


class SlidingWindowLimiter:
    def __init__(self, limit: int = CHAT_LIMIT, window_sec: int = CHAT_WINDOW_SEC) -> None:
        self.limit = limit
        self.window_sec = window_sec
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str) -> Tuple[bool, int]:
        """
        Return (allowed, retry_after_sec).
        """
        now = time.time()
        with self._lock:
            q = self._hits[key]
            cutoff = now - self.window_sec
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.limit:
                retry = int(max(1, self.window_sec - (now - q[0])))
                return False, retry
            q.append(now)
            return True, 0


chat_limiter = SlidingWindowLimiter()
public_write_limiter = SlidingWindowLimiter(
    limit=PUBLIC_WRITE_LIMIT, window_sec=PUBLIC_WRITE_WINDOW_SEC
)
client_event_limiter = SlidingWindowLimiter(
    limit=CLIENT_EVENT_LIMIT, window_sec=CLIENT_EVENT_WINDOW_SEC
)
