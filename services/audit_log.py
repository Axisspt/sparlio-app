"""
Security / payment audit trail (SQLite when possible, memory fallback).
Admin-readable via /api/admin/audit — not used by frontend.
"""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional

logger = logging.getLogger("sparlio.audit")

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "audit.sqlite3"
MAX_MEMORY = 800


class AuditLog:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._mem: Deque[Dict[str, Any]] = deque(maxlen=MAX_MEMORY)
        self._db_ok = False
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            self._init_db()
            self._db_ok = True
        except Exception as exc:
            logger.warning("audit sqlite unavailable: %s", exc)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(DB_PATH), check_same_thread=False, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS security_audit (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  created_at REAL NOT NULL,
                  action TEXT NOT NULL,
                  actor TEXT,
                  outcome TEXT,
                  meta_json TEXT
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_audit_created ON security_audit(created_at DESC)"
            )

    def record(
        self,
        action: str,
        *,
        actor: str = "",
        outcome: str = "ok",
        meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        row = {
            "created_at": time.time(),
            "action": (action or "event")[:80],
            "actor": (actor or "")[:200],
            "outcome": (outcome or "ok")[:40],
            "meta": meta or {},
        }
        with self._lock:
            self._mem.appendleft(dict(row))
            if not self._db_ok:
                return
            try:
                with self._connect() as conn:
                    conn.execute(
                        "INSERT INTO security_audit(created_at, action, actor, outcome, meta_json) VALUES (?,?,?,?,?)",
                        (
                            row["created_at"],
                            row["action"],
                            row["actor"],
                            row["outcome"],
                            json.dumps(row["meta"], ensure_ascii=False)[:4000],
                        ),
                    )
            except Exception as exc:
                logger.warning("audit write failed: %s", exc)

    def list_recent(self, limit: int = 100) -> List[Dict[str, Any]]:
        limit = max(1, min(500, int(limit)))
        if self._db_ok:
            try:
                with self._connect() as conn:
                    rows = conn.execute(
                        "SELECT id, created_at, action, actor, outcome, meta_json FROM security_audit ORDER BY id DESC LIMIT ?",
                        (limit,),
                    ).fetchall()
                    out = []
                    for r in rows:
                        out.append(
                            {
                                "id": r["id"],
                                "created_at": r["created_at"],
                                "action": r["action"],
                                "actor": r["actor"],
                                "outcome": r["outcome"],
                                "meta": json.loads(r["meta_json"] or "{}"),
                            }
                        )
                    return out
            except Exception as exc:
                logger.warning("audit list failed: %s", exc)
        with self._lock:
            return list(self._mem)[:limit]


audit_log = AuditLog()
