"""
Lightweight admin store for tester feedback + error/query logs.
Uses SQLite when possible; falls back to an in-memory ring buffer.
Never stores API keys or admin tokens.
"""
from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional

logger = logging.getLogger("sparlio.admin_store")

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "admin.sqlite3"
MAX_MEMORY = 500


class AdminStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._mem_feedback: Deque[Dict[str, Any]] = deque(maxlen=MAX_MEMORY)
        self._mem_logs: Deque[Dict[str, Any]] = deque(maxlen=MAX_MEMORY)
        self._db_ok = False
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            self._init_db()
            self._db_ok = True
            logger.info("Admin store SQLite ready at %s", DB_PATH)
        except Exception as exc:
            logger.warning("Admin SQLite unavailable (%s) — using memory buffer", exc)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(DB_PATH), check_same_thread=False, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS feedback (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  created_at REAL NOT NULL,
                  rating INTEGER,
                  message TEXT,
                  page TEXT,
                  meta_json TEXT
                );
                CREATE TABLE IF NOT EXISTS logs (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  created_at REAL NOT NULL,
                  level TEXT,
                  kind TEXT,
                  message TEXT,
                  meta_json TEXT
                );
                """
            )

    def add_feedback(
        self,
        message: str,
        rating: Optional[int] = None,
        page: str = "",
        meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        row = {
            "created_at": time.time(),
            "rating": rating,
            "message": (message or "")[:4000],
            "page": (page or "")[:200],
            "meta": meta or {},
        }
        with self._lock:
            self._mem_feedback.appendleft(dict(row))
            if self._db_ok:
                try:
                    with self._connect() as conn:
                        cur = conn.execute(
                            "INSERT INTO feedback(created_at, rating, message, page, meta_json) VALUES (?,?,?,?,?)",
                            (
                                row["created_at"],
                                row["rating"],
                                row["message"],
                                row["page"],
                                json.dumps(row["meta"], ensure_ascii=False),
                            ),
                        )
                        row["id"] = int(cur.lastrowid)
                except Exception as exc:
                    logger.warning("feedback db write failed: %s", exc)
        return row

    def add_log(
        self,
        message: str,
        level: str = "info",
        kind: str = "app",
        meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        # Scrub obvious secrets from free text
        safe_msg = (message or "")[:4000]
        for needle in ("AIza", "sk-", "Bearer "):
            if needle in safe_msg:
                safe_msg = "[redacted]"
                break
        row = {
            "created_at": time.time(),
            "level": (level or "info")[:32],
            "kind": (kind or "app")[:64],
            "message": safe_msg,
            "meta": meta or {},
        }
        with self._lock:
            self._mem_logs.appendleft(dict(row))
            if self._db_ok:
                try:
                    with self._connect() as conn:
                        cur = conn.execute(
                            "INSERT INTO logs(created_at, level, kind, message, meta_json) VALUES (?,?,?,?,?)",
                            (
                                row["created_at"],
                                row["level"],
                                row["kind"],
                                row["message"],
                                json.dumps(row["meta"], ensure_ascii=False)[:4000],
                            ),
                        )
                        row["id"] = int(cur.lastrowid)
                except Exception as exc:
                    logger.warning("log db write failed: %s", exc)
        return row

    def list_feedback(self, limit: int = 100) -> List[Dict[str, Any]]:
        limit = max(1, min(500, int(limit)))
        if self._db_ok:
            try:
                with self._connect() as conn:
                    rows = conn.execute(
                        "SELECT id, created_at, rating, message, page, meta_json FROM feedback ORDER BY id DESC LIMIT ?",
                        (limit,),
                    ).fetchall()
                    out = []
                    for r in rows:
                        out.append(
                            {
                                "id": r["id"],
                                "created_at": r["created_at"],
                                "rating": r["rating"],
                                "message": r["message"],
                                "page": r["page"],
                                "meta": json.loads(r["meta_json"] or "{}"),
                            }
                        )
                    return out
            except Exception as exc:
                logger.warning("feedback list failed: %s", exc)
        with self._lock:
            return list(self._mem_feedback)[:limit]

    def list_usability_feedback(self, limit: int = 2000) -> List[Dict[str, Any]]:
        """Return stored usability surveys, newest first. Used by the live report."""
        limit = max(1, min(5000, int(limit)))
        if self._db_ok:
            try:
                with self._connect() as conn:
                    rows = conn.execute(
                        "SELECT id, created_at, meta_json FROM feedback ORDER BY id DESC LIMIT ?",
                        (limit,),
                    ).fetchall()
                out = []
                for row in rows:
                    meta = json.loads(row["meta_json"] or "{}")
                    if meta.get("kind") == "usability" and isinstance(meta.get("survey"), dict):
                        out.append({"created_at": row["created_at"], "survey": meta["survey"]})
                return out
            except Exception as exc:
                logger.warning("usability feedback list failed: %s", exc)
        with self._lock:
            out = []
            for row in self._mem_feedback:
                meta = row.get("meta") or {}
                if meta.get("kind") == "usability" and isinstance(meta.get("survey"), dict):
                    out.append({"created_at": row.get("created_at"), "survey": meta["survey"]})
                if len(out) >= limit:
                    break
            return out

    def list_logs(self, limit: int = 100, kind: str = "") -> List[Dict[str, Any]]:
        limit = max(1, min(500, int(limit)))
        if self._db_ok:
            try:
                with self._connect() as conn:
                    if kind:
                        rows = conn.execute(
                            "SELECT id, created_at, level, kind, message, meta_json FROM logs WHERE kind=? ORDER BY id DESC LIMIT ?",
                            (kind, limit),
                        ).fetchall()
                    else:
                        rows = conn.execute(
                            "SELECT id, created_at, level, kind, message, meta_json FROM logs ORDER BY id DESC LIMIT ?",
                            (limit,),
                        ).fetchall()
                    out = []
                    for r in rows:
                        out.append(
                            {
                                "id": r["id"],
                                "created_at": r["created_at"],
                                "level": r["level"],
                                "kind": r["kind"],
                                "message": r["message"],
                                "meta": json.loads(r["meta_json"] or "{}"),
                            }
                        )
                    return out
            except Exception as exc:
                logger.warning("logs list failed: %s", exc)
        with self._lock:
            rows = list(self._mem_logs)
        if kind:
            rows = [r for r in rows if r.get("kind") == kind]
        return rows[:limit]

    def stats(self) -> Dict[str, Any]:
        return {
            "backend": "sqlite" if self._db_ok else "memory",
            "db_path": str(DB_PATH) if self._db_ok else "",
            "feedback_count": len(self.list_feedback(5000)) if self._db_ok else len(self._mem_feedback),
            "logs_count": len(self.list_logs(5000)) if self._db_ok else len(self._mem_logs),
        }


admin_store = AdminStore()


def admin_token_configured() -> bool:
    return bool((os.getenv("ADMIN_TOKEN") or os.getenv("SPARLIO_ADMIN_TOKEN") or "").strip())


def require_admin_token(header_value: Optional[str]) -> bool:
    expected = (os.getenv("ADMIN_TOKEN") or os.getenv("SPARLIO_ADMIN_TOKEN") or "").strip()
    got = (header_value or "").strip()
    return bool(expected) and got == expected and len(expected) >= 8
