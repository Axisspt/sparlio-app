"""
Idempotent core schema / indexes for SQLite + Postgres.
Additive — never drops columns; safe to call on every startup.
"""
from __future__ import annotations

import logging
import os
from typing import Callable

logger = logging.getLogger("sparlio.db_schema")


def _is_pg() -> bool:
    return (os.getenv("DATABASE_URL") or "").strip().startswith("postgres")


def ensure_core_schema(get_conn: Callable) -> None:
    """Create missing tables/indexes used by payments + auth-adjacent data."""
    try:
        conn = get_conn()
    except Exception as exc:
        logger.warning("db_schema: get_conn failed: %s", exc)
        return
    is_pg = _is_pg()
    try:
        cur = conn.cursor()
        if is_pg:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    order_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL DEFAULT '',
                    user_email_or_phone TEXT NOT NULL DEFAULT '',
                    market_name TEXT NOT NULL DEFAULT '',
                    items_json TEXT NOT NULL DEFAULT '[]',
                    total_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                    currency TEXT NOT NULL DEFAULT 'eur',
                    payment_status TEXT NOT NULL DEFAULT 'pending',
                    stripe_session_id TEXT,
                    fulfillment TEXT NOT NULL DEFAULT 'abholung',
                    delivery_address TEXT NOT NULL DEFAULT '',
                    payment_method TEXT NOT NULL DEFAULT 'card',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS stripe_webhook_events (
                    event_id TEXT PRIMARY KEY,
                    processed_at TEXT NOT NULL,
                    event_type TEXT NOT NULL DEFAULT ''
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS idempotency_keys (
                    key TEXT PRIMARY KEY,
                    route TEXT NOT NULL DEFAULT '',
                    response_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                )
                """
            )
            for stmt in (
                "CREATE INDEX IF NOT EXISTS idx_orders_user_id ON orders(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_orders_stripe_session ON orders(stripe_session_id)",
                "CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(payment_status)",
                "CREATE INDEX IF NOT EXISTS idx_idempotency_created ON idempotency_keys(created_at)",
            ):
                try:
                    cur.execute(stmt)
                except Exception:
                    pass
        else:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    order_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL DEFAULT '',
                    user_email_or_phone TEXT NOT NULL DEFAULT '',
                    market_name TEXT NOT NULL DEFAULT '',
                    items_json TEXT NOT NULL DEFAULT '[]',
                    total_amount REAL NOT NULL DEFAULT 0,
                    currency TEXT NOT NULL DEFAULT 'eur',
                    payment_status TEXT NOT NULL DEFAULT 'pending',
                    stripe_session_id TEXT,
                    fulfillment TEXT NOT NULL DEFAULT 'abholung',
                    delivery_address TEXT NOT NULL DEFAULT '',
                    payment_method TEXT NOT NULL DEFAULT 'card',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS stripe_webhook_events (
                    event_id TEXT PRIMARY KEY,
                    processed_at TEXT NOT NULL,
                    event_type TEXT NOT NULL DEFAULT ''
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS idempotency_keys (
                    key TEXT PRIMARY KEY,
                    route TEXT NOT NULL DEFAULT '',
                    response_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                )
                """
            )
            for stmt in (
                "CREATE INDEX IF NOT EXISTS idx_orders_user_id ON orders(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_orders_stripe_session ON orders(stripe_session_id)",
                "CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(payment_status)",
                "CREATE INDEX IF NOT EXISTS idx_idempotency_created ON idempotency_keys(created_at)",
            ):
                try:
                    cur.execute(stmt)
                except Exception:
                    pass
        conn.commit()
        cur.close()
        logger.info("db_schema: core tables/indexes ensured (%s)", "postgres" if is_pg else "sqlite")
    except Exception as exc:
        logger.warning("db_schema ensure failed: %s", exc)
        try:
            conn.rollback()
        except Exception:
            pass
    finally:
        try:
            conn.close()
        except Exception:
            pass
