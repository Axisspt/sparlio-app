"""
Lightweight in-process metrics for Sparlio edge/AI (no external deps).
Safe for Render free tier — process-local counters reset on restart.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict
from typing import Any, Dict


class EdgeMetrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.started_at = time.time()
        self.requests_total = 0
        self.chat_total = 0
        self.chat_errors = 0
        self.chat_rate_limited = 0
        self.provider_success: Dict[str, int] = defaultdict(int)
        self.provider_fail: Dict[str, int] = defaultdict(int)
        self.latency_ms_sum = 0.0
        self.latency_ms_count = 0
        self.counters: Dict[str, int] = defaultdict(int)

    def incr_request(self) -> None:
        with self._lock:
            self.requests_total += 1

    def record_chat(self, *, ok: bool, engine: str = "", latency_ms: float = 0.0) -> None:
        with self._lock:
            self.chat_total += 1
            if not ok:
                self.chat_errors += 1
            if engine and ok:
                self.provider_success[engine] += 1
            elif engine:
                self.provider_fail[engine] += 1
            if latency_ms > 0:
                self.latency_ms_sum += latency_ms
                self.latency_ms_count += 1

    def incr_rate_limited(self) -> None:
        with self._lock:
            self.chat_rate_limited += 1

    def incr(self, name: str, amount: int = 1) -> None:
        with self._lock:
            self.counters[name] += amount

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            avg = (
                round(self.latency_ms_sum / self.latency_ms_count, 1)
                if self.latency_ms_count
                else 0.0
            )
            return {
                "uptime_sec": int(time.time() - self.started_at),
                "requests_total": self.requests_total,
                "chat_total": self.chat_total,
                "chat_errors": self.chat_errors,
                "chat_rate_limited": self.chat_rate_limited,
                "chat_latency_ms_avg": avg,
                "provider_success": dict(self.provider_success),
                "provider_fail": dict(self.provider_fail),
                "counters": dict(self.counters),
            }


metrics = EdgeMetrics()
