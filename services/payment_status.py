"""Allowed payment_status transitions — additive helpers only."""
from __future__ import annotations

from typing import FrozenSet

ALLOWED = {
    "pending": frozenset({"paid", "failed", "cancelled", "pending_demo", "demo_blocked"}),
    "pending_demo": frozenset({"demo_blocked", "paid", "cancelled", "failed"}),
    "paid": frozenset({"refunded"}),
    "demo_blocked": frozenset(),
    "failed": frozenset({"pending"}),
    "cancelled": frozenset({"pending"}),
    "refunded": frozenset(),
}


def can_transition(current: str, new: str) -> bool:
    cur = (current or "pending").strip().lower()
    nxt = (new or "").strip().lower()
    if cur == nxt:
        return True
    allowed: FrozenSet[str] = ALLOWED.get(cur, frozenset({"paid", "failed", "cancelled"}))
    return nxt in allowed


def normalize_status(status: str) -> str:
    s = (status or "pending").strip().lower()
    return s or "pending"
