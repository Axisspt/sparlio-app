"""
Creator Cabin — boss decision HQ + work list for staff (local SQLite).
"""
from __future__ import annotations

import json
import logging
import re
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("sparlio.creator_cabin")

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "creator_cabin.sqlite3"

_AGENT_RE = re.compile(
    r"(?i)(?:^|\n|;|\.|•|-)\s*(nova|sam|mira)\s*[:\-–—]\s*(.+?)(?=(?:\n|;|\.|•|-)\s*(?:nova|sam|mira)\s*[:\-–—]|$)",
    re.S,
)


class CreatorCabin:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._ok = False
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            self._init_db()
            self._ok = True
        except Exception as exc:
            logger.warning("creator_cabin db unavailable: %s", exc)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(DB_PATH), check_same_thread=False, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cabin_tasks (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  created_at REAL NOT NULL,
                  updated_at REAL NOT NULL,
                  title TEXT NOT NULL,
                  body TEXT NOT NULL DEFAULT '',
                  assignee TEXT NOT NULL DEFAULT 'nova',
                  priority INTEGER NOT NULL DEFAULT 3,
                  status TEXT NOT NULL DEFAULT 'open',
                  source TEXT NOT NULL DEFAULT 'boss',
                  meta_json TEXT NOT NULL DEFAULT '{}'
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cabin_settings (
                  key TEXT PRIMARY KEY,
                  value TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def get_setting(self, key: str, default: str = "") -> str:
        if not self._ok:
            return default
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM cabin_settings WHERE key = ?", (key,)
            ).fetchone()
            return str(row["value"]) if row else default

    def set_setting(self, key: str, value: str) -> None:
        if not self._ok:
            return
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO cabin_settings(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
            conn.commit()

    def staff_assist_access(self) -> bool:
        return self.get_setting("staff_assist_access", "0") == "1"

    def set_staff_assist_access(self, on: bool) -> bool:
        self.set_setting("staff_assist_access", "1" if on else "0")
        return on

    @staticmethod
    def _row(r: sqlite3.Row) -> Dict[str, Any]:
        now = time.time()
        created = float(r["created_at"] or now)
        age_sec = max(0, int(now - created))
        try:
            meta = json.loads(r["meta_json"] or "{}")
        except Exception:
            meta = {}
        return {
            "id": int(r["id"]),
            "created_at": created,
            "updated_at": float(r["updated_at"] or created),
            "title": r["title"] or "",
            "body": r["body"] or "",
            "assignee": (r["assignee"] or "nova").lower(),
            "priority": int(r["priority"] or 3),
            "status": r["status"] or "open",
            "source": r["source"] or "boss",
            "meta": meta if isinstance(meta, dict) else {},
            "age_sec": age_sec,
            "age_label": _age_label(age_sec),
        }

    def list_tasks(self, status: str = "open", limit: int = 80) -> List[Dict[str, Any]]:
        if not self._ok:
            return []
        status = (status or "open").strip().lower()
        with self._lock, self._connect() as conn:
            if status in ("all", "*"):
                rows = conn.execute(
                    "SELECT * FROM cabin_tasks ORDER BY "
                    "CASE status WHEN 'open' THEN 0 WHEN 'doing' THEN 1 ELSE 2 END, "
                    "priority ASC, created_at ASC LIMIT ?",
                    (int(limit),),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM cabin_tasks WHERE status = ? "
                    "ORDER BY priority ASC, created_at ASC LIMIT ?",
                    (status, int(limit)),
                ).fetchall()
        return [self._row(r) for r in rows]

    def add_task(
        self,
        title: str,
        *,
        body: str = "",
        assignee: str = "nova",
        priority: int = 3,
        source: str = "boss",
        meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not self._ok:
            raise RuntimeError("cabin db unavailable")
        now = time.time()
        assignee = (assignee or "nova").strip().lower()
        if assignee not in ("nova", "sam", "mira"):
            assignee = "nova"
        priority = max(1, min(5, int(priority or 3)))
        title = (title or "").strip()[:400]
        body = (body or "").strip()[:4000]
        if not title:
            raise ValueError("empty task")
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO cabin_tasks(created_at, updated_at, title, body, assignee, priority, status, source, meta_json) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    now,
                    now,
                    title,
                    body,
                    assignee,
                    priority,
                    "open",
                    source,
                    json.dumps(meta or {}, ensure_ascii=False),
                ),
            )
            conn.commit()
            tid = int(cur.lastrowid)
            row = conn.execute("SELECT * FROM cabin_tasks WHERE id = ?", (tid,)).fetchone()
        return self._row(row)

    def update_task(self, task_id: int, **fields: Any) -> Optional[Dict[str, Any]]:
        if not self._ok:
            return None
        allowed = {"title", "body", "assignee", "priority", "status"}
        sets = []
        vals: List[Any] = []
        for k, v in fields.items():
            if k not in allowed or v is None:
                continue
            if k == "assignee":
                v = str(v).strip().lower()
                if v not in ("nova", "sam", "mira"):
                    continue
            if k == "priority":
                v = max(1, min(5, int(v)))
            if k == "status":
                v = str(v).strip().lower()
                if v not in ("open", "doing", "done", "later"):
                    continue
            sets.append(f"{k} = ?")
            vals.append(v)
        if not sets:
            return self.get_task(task_id)
        sets.append("updated_at = ?")
        vals.append(time.time())
        vals.append(int(task_id))
        with self._lock, self._connect() as conn:
            conn.execute(
                f"UPDATE cabin_tasks SET {', '.join(sets)} WHERE id = ?",
                tuple(vals),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM cabin_tasks WHERE id = ?", (int(task_id),)
            ).fetchone()
        return self._row(row) if row else None

    def get_task(self, task_id: int) -> Optional[Dict[str, Any]]:
        if not self._ok:
            return None
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM cabin_tasks WHERE id = ?", (int(task_id),)
            ).fetchone()
        return self._row(row) if row else None

    def claim_next(self, assignee: str) -> Optional[Dict[str, Any]]:
        """Staff takes oldest highest-priority open task for them (or unassigned nova pool)."""
        assignee = (assignee or "nova").strip().lower()
        open_tasks = self.list_tasks("open", 100)
        mine = [t for t in open_tasks if t["assignee"] == assignee]
        if not mine:
            return None
        # already sorted by priority then age
        t = mine[0]
        return self.update_task(t["id"], status="doing")

    def parse_boss_command(self, text: str) -> List[Dict[str, Any]]:
        """
        Split boss message into tasks.
        Patterns:
          Sam: fix password for x
          Mira: reply to chat
          Nova: prioritize bugs
        Or bullet lines without names → Nova.
        """
        raw = (text or "").strip()
        if not raw:
            return []
        found: List[Dict[str, Any]] = []
        for m in _AGENT_RE.finditer("\n" + raw):
            agent = m.group(1).lower()
            body = re.sub(r"\s+", " ", (m.group(2) or "").strip())
            if body:
                found.append({"assignee": agent, "title": body[:400], "body": body})
        if found:
            return found
        # fallback: whole message as one Nova task
        return [{"assignee": "nova", "title": raw[:400], "body": raw}]

    def create_from_boss(self, text: str, priority: int = 3) -> List[Dict[str, Any]]:
        created = []
        for item in self.parse_boss_command(text):
            created.append(
                self.add_task(
                    item["title"],
                    body=item.get("body") or "",
                    assignee=item.get("assignee") or "nova",
                    priority=priority,
                    source="boss",
                )
            )
        return created


def _age_label(sec: int) -> str:
    if sec < 60:
        return f"{sec}s"
    if sec < 3600:
        return f"{sec // 60}m"
    if sec < 86400:
        return f"{sec // 3600}h"
    return f"{sec // 86400}d"


creator_cabin = CreatorCabin()
