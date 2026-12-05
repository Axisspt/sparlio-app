"""Short-TTL idempotency store for checkout (and similar) POST routes."""
from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger("sparlio.idempotency")

TTL_SEC = int(os.getenv("IDEMPOTENCY_TTL_SEC") or "86400")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_pg() -> bool:
    return (os.getenv("DATABASE_URL") or "").strip().startswith("postgres")


def get_cached(get_conn: Callable, key: str, route: str) -> Optional[Dict[str, Any]]:
    key = (key or "").strip()[:200]
    if not key:
        return None
    conn = get_conn()
    try:
        cur = conn.cursor()
        q = "SELECT response_json, created_at FROM idempotency_keys WHERE key = ?"
        if _is_pg():
            q = q.replace("?", "%s")
        cur.execute(q, (key,))
        row = cur.fetchone()
        if row is None:
            return None
        if isinstance(row, dict):
            raw, created = row.get("response_json"), row.get("created_at")
        else:
            raw, created = row[0], row[1]
        # Soft TTL via created_at ISO parse; ignore stale
        try:
            created_ts = datetime.fromisoformat(str(created).replace("Z", "+00:00")).timestamp()
            if time.time() - created_ts > TTL_SEC:
                return None
        except Exception:
            pass
        data = json.loads(raw) if isinstance(raw, str) else raw
        if isinstance(data, dict) and data.get("_route") == route:
            out = dict(data)
            out.pop("_route", None)
            return out
        return data if isinstance(data, dict) else None
    except Exception as exc:
        logger.warning("idempotency get failed: %s", exc)
        return None
    finally:
        try:
            conn.close()
        except Exception:
            pass


def put_cached(get_conn: Callable, key: str, route: str, response: Dict[str, Any]) -> None:
    key = (key or "").strip()[:200]
    if not key:
        return
    payload = dict(response)
    payload["_route"] = route
    raw = json.dumps(payload, ensure_ascii=False)[:20000]
    conn = get_conn()
    try:
        cur = conn.cursor()
        if _is_pg():
            cur.execute(
                """
                INSERT INTO idempotency_keys (key, route, response_json, created_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (key) DO UPDATE SET
                    route = EXCLUDED.route,
                    response_json = EXCLUDED.response_json,
                    created_at = EXCLUDED.created_at
                """,
                (key, route, raw, _utc_now()),
            )
        else:
            cur.execute(
                """
                INSERT INTO idempotency_keys (key, route, response_json, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    route = excluded.route,
                    response_json = excluded.response_json,
                    created_at = excluded.created_at
                """,
                (key, route, raw, _utc_now()),
            )
        conn.commit()
        cur.close()
    except Exception as exc:
        logger.warning("idempotency put failed: %s", exc)
        try:
            conn.rollback()
        except Exception:
            pass
    finally:
        try:
            conn.close()
        except Exception:
            pass
