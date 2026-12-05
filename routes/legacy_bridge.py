"""
Optional legacy automation/routines mount on a dedicated SQLite file.
Enabled only when SPARLIO_LEGACY_ROUTINES=1 — keeps auth/payments DB untouched.
"""
from __future__ import annotations

import logging
import os
import sqlite3
from pathlib import Path

from fastapi import FastAPI

logger = logging.getLogger("sparlio.legacy_bridge")

ROOT = Path(__file__).resolve().parent.parent
LEGACY_DB = ROOT / "data" / "sparlio_legacy.db"


def _legacy_enabled() -> bool:
    return (os.getenv("SPARLIO_LEGACY_ROUTINES") or "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def _ensure_stub_tables(conn: sqlite3.Connection) -> None:
    """Legacy run endpoints expect old monolith tables — create stubs in isolated DB only."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS items (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL,
          qty TEXT DEFAULT '1x',
          category TEXT DEFAULT '',
          done INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS orders (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          code TEXT,
          chain TEXT,
          branch TEXT,
          total_eur REAL,
          fulfillment_type TEXT,
          payment_method TEXT,
          delivery_address TEXT,
          status TEXT,
          expires_at TEXT
        );
        """
    )
    conn.commit()


def _get_legacy_conn():
    LEGACY_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(LEGACY_DB), check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    _ensure_stub_tables(conn)
    return conn


def mount_legacy_if_enabled(app: FastAPI) -> None:
    if not _legacy_enabled():
        return
    try:
        from automation_api import register_automation
        from routines_api import register_routines

        def all_items_fn():
            conn = _get_legacy_conn()
            try:
                rows = [dict(r) for r in conn.execute("SELECT * FROM items ORDER BY id DESC").fetchall()]
                return rows
            finally:
                conn.close()

        register_automation(app, _get_legacy_conn, all_items_fn)
        register_routines(app, _get_legacy_conn, all_items_fn)
        logger.info("Legacy automation/routines mounted on %s", LEGACY_DB)
        print(f"Sparlio legacy routines: enabled → {LEGACY_DB}")
    except Exception as exc:
        logger.warning("Legacy routines mount failed: %s", exc)
        print(f"WARNING: legacy routines mount failed: {exc}")
