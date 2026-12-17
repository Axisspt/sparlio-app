"""
Creator moderation: user sanctions + per-page info/feature gates.
Local SQLite under data/creator_moderation.sqlite3 — not pushed remotely by default.
"""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("sparlio.creator_moderation")

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "creator_moderation.sqlite3"

PAGES = ("location", "payment", "markets", "liste")

DEFAULT_PAGES: Dict[str, Dict[str, Any]] = {
    "location": {
        "enabled": True,
        "show_gps": True,
        "show_search": True,
        "show_city_label": True,
        "allow_change": True,
        "message": "",
    },
    "payment": {
        "enabled": True,
        "methods_allowed": ["card", "sepa", "klarna", "paypal", "gpay", "apay", "coupon"],
        "show_save_method": True,
        "show_price_breakdown": True,
        "allow_checkout": True,
        "message": "",
    },
    "markets": {
        "enabled": True,
        "blacklist": [],
        "show_distance": True,
        "show_prices": True,
        "show_specialty": True,
        "show_open_filter": True,
        "allow_choose": True,
        "message": "",
    },
    "liste": {
        "enabled": True,
        "allow_create": True,
        "allow_edit": True,
        "allow_share": True,
        "show_alt_markets": True,
        "show_prices": True,
        "max_items": 500,
        "message": "",
    },
}


class CreatorModeration:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._ok = False
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            self._init_db()
            self._ok = True
        except Exception as exc:
            logger.warning("creator_moderation db unavailable: %s", exc)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(DB_PATH), check_same_thread=False, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS page_policy (
                  page TEXT PRIMARY KEY,
                  policy_json TEXT NOT NULL,
                  updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS users_mod (
                  email TEXT PRIMARY KEY,
                  status TEXT NOT NULL DEFAULT 'ok',
                  warnings_json TEXT NOT NULL DEFAULT '[]',
                  limits_json TEXT NOT NULL DEFAULT '{}',
                  note TEXT NOT NULL DEFAULT '',
                  updated_at REAL NOT NULL,
                  updated_by TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS actions (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  created_at REAL NOT NULL,
                  actor TEXT NOT NULL,
                  action TEXT NOT NULL,
                  target TEXT NOT NULL,
                  detail_json TEXT NOT NULL DEFAULT '{}'
                );
                """
            )
            for page, policy in DEFAULT_PAGES.items():
                cur = conn.execute("SELECT page FROM page_policy WHERE page=?", (page,))
                if not cur.fetchone():
                    conn.execute(
                        "INSERT INTO page_policy(page, policy_json, updated_at) VALUES (?,?,?)",
                        (page, json.dumps(policy, ensure_ascii=False), time.time()),
                    )

    def _log(self, actor: str, action: str, target: str, detail: Optional[Dict[str, Any]] = None) -> None:
        if not self._ok:
            return
        try:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO actions(created_at, actor, action, target, detail_json) VALUES (?,?,?,?,?)",
                    (
                        time.time(),
                        (actor or "")[:120],
                        (action or "")[:64],
                        (target or "")[:200],
                        json.dumps(detail or {}, ensure_ascii=False)[:4000],
                    ),
                )
        except Exception as exc:
            logger.warning("moderation log failed: %s", exc)

    def get_page(self, page: str) -> Dict[str, Any]:
        page = (page or "").strip().lower()
        base = dict(DEFAULT_PAGES.get(page) or {})
        if page not in DEFAULT_PAGES or not self._ok:
            return base
        with self._lock:
            try:
                with self._connect() as conn:
                    row = conn.execute(
                        "SELECT policy_json FROM page_policy WHERE page=?", (page,)
                    ).fetchone()
                    if not row:
                        return base
                    data = json.loads(row["policy_json"] or "{}")
                    if isinstance(data, dict):
                        merged = dict(base)
                        merged.update(data)
                        if page == "markets":
                            bl = merged.get("blacklist") or []
                            merged["blacklist"] = [str(x).strip() for x in bl if str(x).strip()]
                        if page == "payment":
                            allowed = merged.get("methods_allowed") or base["methods_allowed"]
                            merged["methods_allowed"] = [str(x).strip().lower() for x in allowed if str(x).strip()]
                        return merged
            except Exception as exc:
                logger.warning("get_page failed: %s", exc)
        return base

    def set_page(self, page: str, policy: Dict[str, Any], actor: str = "") -> Dict[str, Any]:
        page = (page or "").strip().lower()
        if page not in DEFAULT_PAGES:
            raise ValueError("Unknown page")
        merged = self.get_page(page)
        for k, v in (policy or {}).items():
            if k in DEFAULT_PAGES[page] or k in merged:
                merged[k] = v
        # normalize
        if page == "markets":
            bl = merged.get("blacklist") or []
            if isinstance(bl, str):
                bl = [x.strip() for x in bl.split(",") if x.strip()]
            merged["blacklist"] = [str(x).strip() for x in bl if str(x).strip()][:200]
        if page == "payment":
            allowed = merged.get("methods_allowed") or []
            if isinstance(allowed, str):
                allowed = [x.strip() for x in allowed.split(",") if x.strip()]
            merged["methods_allowed"] = [str(x).strip().lower() for x in allowed if str(x).strip()]
        if page == "liste":
            try:
                merged["max_items"] = max(1, min(5000, int(merged.get("max_items") or 500)))
            except Exception:
                merged["max_items"] = 500
        if not self._ok:
            return merged
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO page_policy(page, policy_json, updated_at) VALUES (?,?,?) "
                    "ON CONFLICT(page) DO UPDATE SET policy_json=excluded.policy_json, updated_at=excluded.updated_at",
                    (page, json.dumps(merged, ensure_ascii=False), time.time()),
                )
        self._log(actor, "set_page", page, {"keys": list((policy or {}).keys())})
        return merged

    def all_pages(self) -> Dict[str, Dict[str, Any]]:
        return {p: self.get_page(p) for p in PAGES}

    def get_user(self, email: str) -> Dict[str, Any]:
        email = (email or "").strip().lower()
        empty = {
            "email": email,
            "status": "ok",
            "warnings": [],
            "limits": {},
            "note": "",
            "updated_at": None,
            "updated_by": "",
        }
        if not email or not self._ok:
            return empty
        with self._lock:
            try:
                with self._connect() as conn:
                    row = conn.execute(
                        "SELECT * FROM users_mod WHERE email=?", (email,)
                    ).fetchone()
                    if not row:
                        return empty
                    return {
                        "email": row["email"],
                        "status": row["status"] or "ok",
                        "warnings": json.loads(row["warnings_json"] or "[]"),
                        "limits": json.loads(row["limits_json"] or "{}"),
                        "note": row["note"] or "",
                        "updated_at": row["updated_at"],
                        "updated_by": row["updated_by"] or "",
                    }
            except Exception as exc:
                logger.warning("get_user mod failed: %s", exc)
                return empty

    def _save_user(self, data: Dict[str, Any], actor: str) -> Dict[str, Any]:
        email = (data.get("email") or "").strip().lower()
        if not email:
            raise ValueError("email required")
        data["email"] = email
        data["updated_at"] = time.time()
        data["updated_by"] = (actor or "")[:120]
        if not self._ok:
            return data
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO users_mod(email, status, warnings_json, limits_json, note, updated_at, updated_by) "
                    "VALUES (?,?,?,?,?,?,?) "
                    "ON CONFLICT(email) DO UPDATE SET "
                    "status=excluded.status, warnings_json=excluded.warnings_json, "
                    "limits_json=excluded.limits_json, note=excluded.note, "
                    "updated_at=excluded.updated_at, updated_by=excluded.updated_by",
                    (
                        email,
                        (data.get("status") or "ok")[:32],
                        json.dumps(data.get("warnings") or [], ensure_ascii=False),
                        json.dumps(data.get("limits") or {}, ensure_ascii=False),
                        (data.get("note") or "")[:1000],
                        data["updated_at"],
                        data["updated_by"],
                    ),
                )
        return data

    def warn_user(self, email: str, message: str, actor: str = "") -> Dict[str, Any]:
        u = self.get_user(email)
        warnings = list(u.get("warnings") or [])
        warnings.append(
            {
                "at": time.time(),
                "by": actor,
                "message": (message or "").strip()[:500],
            }
        )
        u["warnings"] = warnings[-20:]
        if u.get("status") == "ok":
            u["status"] = "warned"
        if message:
            u["note"] = (message or "")[:500]
        out = self._save_user(u, actor)
        self._log(actor, "warn", email, {"message": message[:200]})
        return out

    def limit_user(
        self,
        email: str,
        limits: Dict[str, bool],
        note: str = "",
        actor: str = "",
    ) -> Dict[str, Any]:
        u = self.get_user(email)
        cur = dict(u.get("limits") or {})
        for page in PAGES:
            if page in (limits or {}):
                cur[page] = bool(limits[page])
        u["limits"] = cur
        u["status"] = "limited" if any(cur.values()) else (u.get("status") if u.get("status") != "limited" else "ok")
        if u.get("status") == "banned":
            pass
        elif any(cur.values()):
            u["status"] = "limited"
        elif u.get("status") == "limited":
            u["status"] = "warned" if u.get("warnings") else "ok"
        if note:
            u["note"] = note[:500]
        out = self._save_user(u, actor)
        self._log(actor, "limit", email, {"limits": cur})
        return out

    def set_status(self, email: str, status: str, note: str = "", actor: str = "") -> Dict[str, Any]:
        status = (status or "ok").strip().lower()
        if status not in ("ok", "warned", "limited", "banned"):
            raise ValueError("Invalid status")
        u = self.get_user(email)
        u["status"] = status
        if note:
            u["note"] = note[:500]
        if status == "ok":
            u["limits"] = {}
        out = self._save_user(u, actor)
        self._log(actor, "status:" + status, email, {"note": note[:200]})
        return out

    def clear_user(self, email: str, actor: str = "") -> Dict[str, Any]:
        email = (email or "").strip().lower()
        if self._ok and email:
            with self._lock:
                with self._connect() as conn:
                    conn.execute("DELETE FROM users_mod WHERE email=?", (email,))
        self._log(actor, "clear_mod", email, {})
        return self.get_user(email)

    def list_moderated(self, limit: int = 100) -> List[Dict[str, Any]]:
        limit = max(1, min(500, int(limit)))
        if not self._ok:
            return []
        with self._lock:
            try:
                with self._connect() as conn:
                    rows = conn.execute(
                        "SELECT * FROM users_mod ORDER BY updated_at DESC LIMIT ?",
                        (limit,),
                    ).fetchall()
                    out = []
                    for row in rows:
                        out.append(
                            {
                                "email": row["email"],
                                "status": row["status"],
                                "warnings": json.loads(row["warnings_json"] or "[]"),
                                "limits": json.loads(row["limits_json"] or "{}"),
                                "note": row["note"] or "",
                                "updated_at": row["updated_at"],
                                "updated_by": row["updated_by"] or "",
                            }
                        )
                    return out
            except Exception as exc:
                logger.warning("list_moderated failed: %s", exc)
                return []

    def runtime_for(self, email: Optional[str] = None) -> Dict[str, Any]:
        pages = self.all_pages()
        user_mod = self.get_user(email) if email else {
            "email": "",
            "status": "ok",
            "warnings": [],
            "limits": {},
            "note": "",
        }
        # Apply per-user page limits on top of global policy
        limited = dict(user_mod.get("limits") or {})
        effective = {}
        for page, pol in pages.items():
            p = dict(pol)
            if user_mod.get("status") == "banned":
                p["enabled"] = False
                p["message"] = p.get("message") or "Konto gesperrt. Bitte Support kontaktieren."
            elif limited.get(page):
                p["enabled"] = False
                p["message"] = p.get("message") or (
                    user_mod.get("note")
                    or f"Eingeschränkt für {page} durch Creator Ops."
                )
            effective[page] = p
        return {
            "pages": effective,
            "user": {
                "email": user_mod.get("email") or "",
                "status": user_mod.get("status") or "ok",
                "warnings": user_mod.get("warnings") or [],
                "note": user_mod.get("note") or "",
                "limits": limited,
            },
            "banned": (user_mod.get("status") or "") == "banned",
        }


creator_moderation = CreatorModeration()
