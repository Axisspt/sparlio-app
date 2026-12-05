"""
Lightweight "self-improve" memory for Sparlio persona.

This is NOT neural-network training. It stores short preference notes from
creator feedback / high-rated tips and injects them into prompts so Sparlio
adapts tone over time on this server.
"""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("sparlio.persona_memory")

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "persona_memory.sqlite3"
MAX_PROMPT_NOTES = 12


class PersonaMemory:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._ok = False
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            self._init()
            self._ok = True
        except Exception as exc:
            logger.warning("persona memory unavailable: %s", exc)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(DB_PATH), check_same_thread=False, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS persona_notes (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  created_at REAL NOT NULL,
                  audience TEXT NOT NULL,
                  note TEXT NOT NULL,
                  weight REAL NOT NULL DEFAULT 1.0,
                  meta_json TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_persona_audience ON persona_notes(audience, weight DESC);
                """
            )

    def remember(
        self,
        note: str,
        *,
        audience: str = "public",
        weight: float = 1.0,
        meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        text = (note or "").strip()[:500]
        if not text:
            return
        audience = (audience or "public")[:40]
        with self._lock:
            if not self._ok:
                return
            try:
                with self._connect() as conn:
                    conn.execute(
                        "INSERT INTO persona_notes(created_at, audience, note, weight, meta_json) VALUES (?,?,?,?,?)",
                        (
                            time.time(),
                            audience,
                            text,
                            float(weight),
                            json.dumps(meta or {}, ensure_ascii=False)[:1000],
                        ),
                    )
            except Exception as exc:
                logger.warning("persona remember failed: %s", exc)

    def notes_for_prompt(self, *, creator_mode: bool = False, limit: int = MAX_PROMPT_NOTES) -> str:
        audience = "creator" if creator_mode else "public"
        rows: List[str] = []
        with self._lock:
            if not self._ok:
                return ""
            try:
                with self._connect() as conn:
                    cur = conn.execute(
                        """
                        SELECT note FROM persona_notes
                        WHERE audience IN (?, 'all')
                        ORDER BY weight DESC, id DESC
                        LIMIT ?
                        """,
                        (audience, max(1, min(30, limit))),
                    )
                    rows = [str(r["note"]) for r in cur.fetchall() if r["note"]]
            except Exception as exc:
                logger.warning("persona notes read failed: %s", exc)
                return ""
        if not rows:
            return ""
        bullet = "\n".join(f"- {n}" for n in rows)
        return (
            "\n\n# Learned Sparlio preferences (from this deployment's memory — adapt lightly)\n"
            + bullet
        )

    def list_notes(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            if not self._ok:
                return []
            try:
                with self._connect() as conn:
                    cur = conn.execute(
                        "SELECT id, created_at, audience, note, weight FROM persona_notes ORDER BY id DESC LIMIT ?",
                        (max(1, min(200, limit)),),
                    )
                    return [dict(r) for r in cur.fetchall()]
            except Exception:
                return []


persona_memory = PersonaMemory()
