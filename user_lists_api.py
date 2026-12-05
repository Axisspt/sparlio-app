"""Per-user shopping list sync — always scoped to the authenticated session user_id."""
from __future__ import annotations

import copy
import json
import sqlite3
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

import env_bootstrap  # noqa: F401
from auth_api import DATABASE_URL, require_user

router = APIRouter(prefix="/api/user-lists", tags=["user-lists"])

SQLITE_PATH = "sparlio_auth.db"


def get_conn():
    if DATABASE_URL.startswith("postgres"):
        import psycopg2

        return psycopg2.connect(DATABASE_URL)
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _is_pg() -> bool:
    return DATABASE_URL.startswith("postgres")


def _ensure_column(cur, table: str, column: str, typedef: str) -> None:
    if _is_pg():
        cur.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {typedef}")
    else:
        cols = {r[1] for r in cur.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {typedef}")


def init_lists_table():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS user_lists (
            email TEXT PRIMARY KEY,
            lists_json TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    _ensure_column(cur, "user_lists", "user_id", "TEXT")
    conn.commit()
    cur.execute("SELECT email, user_id FROM user_lists")
    rows = cur.fetchall()
    for row in rows:
        email = row[0] if not isinstance(row, dict) else row["email"]
        uid = row[1] if not isinstance(row, dict) else row.get("user_id")
        if not uid:
            if _is_pg():
                cur.execute("UPDATE user_lists SET user_id = %s WHERE email = %s", (email, email))
            else:
                cur.execute("UPDATE user_lists SET user_id = ? WHERE email = ?", (email, email))
    conn.commit()
    cur.close()
    conn.close()


init_lists_table()


def _normalize_payload(raw: Any) -> Dict[str, Any]:
    """
    Canonical cloud shape:
      { "activeId": str, "defaultListId": str, "lists": { id: { name, items: [...] } } }
    Also accepts legacy array: [{ id, name, items }, ...]
    """
    if raw is None:
        return {"activeId": None, "defaultListId": None, "lists": {}}
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return {"activeId": None, "defaultListId": None, "lists": {}}
    if isinstance(raw, list):
        lists: Dict[str, Any] = {}
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            lid = str(entry.get("id") or ("l_" + uuid.uuid4().hex[:8]))
            lists[lid] = {
                "name": entry.get("name") or "Liste",
                "items": list(entry.get("items") or []) if isinstance(entry.get("items"), list) else [],
            }
        first = next(iter(lists), None)
        return {"activeId": first, "defaultListId": first, "lists": lists}
    if isinstance(raw, dict):
        lists_obj = raw.get("lists")
        if isinstance(lists_obj, dict):
            cleaned = {}
            for lid, lst in lists_obj.items():
                if not isinstance(lst, dict):
                    continue
                cleaned[str(lid)] = {
                    "name": lst.get("name") or "Liste",
                    "items": list(lst.get("items") or []) if isinstance(lst.get("items"), list) else [],
                }
            active = raw.get("activeId")
            if active and str(active) not in cleaned:
                active = next(iter(cleaned), None)
            default = raw.get("defaultListId") or active
            return {
                "activeId": str(active) if active else None,
                "defaultListId": str(default) if default else None,
                "lists": cleaned,
            }
        # dict of id -> list without wrapper
        if raw and all(isinstance(v, dict) and ("items" in v or "name" in v) for v in raw.values()):
            cleaned = {}
            for lid, lst in raw.items():
                cleaned[str(lid)] = {
                    "name": lst.get("name") or "Liste",
                    "items": list(lst.get("items") or []) if isinstance(lst.get("items"), list) else [],
                }
            first = next(iter(cleaned), None)
            return {"activeId": first, "defaultListId": first, "lists": cleaned}
    return {"activeId": None, "defaultListId": None, "lists": {}}


def _merge_items(account_items: List[Any], guest_items: List[Any]) -> List[Any]:
    out: List[Any] = []
    seen = set()
    for src in (guest_items or []) + (account_items or []):
        if not isinstance(src, dict):
            continue
        name = str(src.get("name") or "").strip()
        key = name.casefold()
        if not key or key in seen:
            # Prefer guest checked/price if duplicate already added from guest first
            continue
        seen.add(key)
        out.append(
            {
                "name": name,
                "price": float(src.get("price") or 1.39),
                "checked": bool(src.get("checked", True)),
            }
        )
    # Second pass: if guest had same name with checked true, ensure checked
    guest_checked = {
        str(it.get("name") or "").strip().casefold(): bool(it.get("checked"))
        for it in (guest_items or [])
        if isinstance(it, dict) and it.get("name")
    }
    for it in out:
        k = str(it.get("name") or "").casefold()
        if k in guest_checked and guest_checked[k]:
            it["checked"] = True
    return out


def merge_guest_into_account(guest_raw: Any, account_raw: Any) -> Dict[str, Any]:
    """Guest wins on conflicts for active list selection; items are unioned by name."""
    guest = _normalize_payload(guest_raw)
    account = _normalize_payload(account_raw)
    merged_lists: Dict[str, Any] = {}

    # Start with account lists
    for lid, lst in (account.get("lists") or {}).items():
        merged_lists[lid] = copy.deepcopy(lst)

    # Merge / add guest lists
    for lid, lst in (guest.get("lists") or {}).items():
        if lid in merged_lists:
            merged_lists[lid] = {
                "name": lst.get("name") or merged_lists[lid].get("name") or "Liste",
                "items": _merge_items(merged_lists[lid].get("items") or [], lst.get("items") or []),
            }
        else:
            # Avoid id collision with different content — keep guest id
            merged_lists[lid] = copy.deepcopy(lst)

    active = guest.get("activeId") or account.get("activeId")
    if active and active not in merged_lists:
        active = next(iter(merged_lists), None)
    default = guest.get("defaultListId") or account.get("defaultListId") or active
    if default and default not in merged_lists:
        default = active
    return {
        "activeId": active,
        "defaultListId": default,
        "lists": merged_lists,
    }


def _load_raw_for(email: str, user_id: str) -> Any:
    is_pg = _is_pg()
    q = "SELECT lists_json FROM user_lists WHERE email = ? OR user_id = ?"
    if is_pg:
        q = q.replace("?", "%s")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(q, (email, user_id or email))
    row = cur.fetchone()
    cur.close()
    conn.close()
    if not row:
        return None
    raw = row[0] if not isinstance(row, dict) else row["lists_json"]
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except Exception:
            return None
    return raw


def _save_for(email: str, user_id: str, payload: Dict[str, Any]) -> None:
    blob = json.dumps(payload, ensure_ascii=False)
    is_pg = _is_pg()
    conn = get_conn()
    cur = conn.cursor()
    if is_pg:
        cur.execute(
            """
            INSERT INTO user_lists (email, user_id, lists_json, updated_at)
            VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (email) DO UPDATE
            SET lists_json = EXCLUDED.lists_json,
                user_id = EXCLUDED.user_id,
                updated_at = CURRENT_TIMESTAMP
            """,
            (email, user_id, blob),
        )
    else:
        cur.execute(
            """
            INSERT INTO user_lists (email, user_id, lists_json, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(email) DO UPDATE
            SET lists_json = excluded.lists_json,
                user_id = excluded.user_id,
                updated_at = CURRENT_TIMESTAMP
            """,
            (email, user_id, blob),
        )
    conn.commit()
    cur.close()
    conn.close()


class SaveListsReq(BaseModel):
    email: str = ""
    lists_data: Any = None
    user_id: str = ""
    state: Any = None  # preferred: { activeId, lists, defaultListId }


class MergeListsReq(BaseModel):
    guest_state: Any = None
    guest_lists: Any = None  # legacy alias


@router.get("/me")
async def get_my_lists(
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    user = require_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    return await _fetch_lists_for(user["email"], user["user_id"])


@router.post("/merge")
async def merge_guest_lists(
    req: MergeListsReq,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    """Merge guest (local) lists into the authenticated account, then persist."""
    user = require_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    email = user["email"]
    user_id = user["user_id"] or email
    account_raw = _load_raw_for(email, user_id)
    guest_raw = req.guest_state if req.guest_state is not None else req.guest_lists
    merged = merge_guest_into_account(guest_raw, account_raw)
    _save_for(email, user_id, merged)
    return {"ok": True, "user_id": user_id, "state": merged, "lists": merged}


@router.get("/{email}")
async def get_user_lists(
    email: str,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    """Legacy path — auth required; only returns the caller's own lists."""
    user = require_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    requested = email.strip().lower()
    if requested and requested != user["email"]:
        raise HTTPException(403, "Kein Zugriff auf fremde Listen.")
    return await _fetch_lists_for(user["email"], user["user_id"])


async def _fetch_lists_for(email: str, user_id: str):
    raw = _load_raw_for(email, user_id)
    if raw is None:
        empty = {"activeId": None, "defaultListId": None, "lists": {}}
        return {"ok": True, "lists": empty, "state": empty, "user_id": user_id}
    normalized = _normalize_payload(raw)
    return {"ok": True, "lists": normalized, "state": normalized, "user_id": user_id}


@router.post("/save")
async def save_user_lists(
    req: SaveListsReq,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    user = require_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    email = user["email"]
    user_id = user["user_id"] or email
    if req.email and req.email.strip().lower() not in ("", email):
        raise HTTPException(403, "Kein Zugriff auf fremde Listen.")

    payload = _normalize_payload(req.state if req.state is not None else req.lists_data)
    try:
        blob = json.dumps(payload, ensure_ascii=False)
    except Exception:
        raise HTTPException(400, "Listen-Daten ungültig.")
    if len(blob.encode("utf-8")) > 750_000:
        raise HTTPException(413, "Listen-Daten zu groß.")
    lists = payload.get("lists") if isinstance(payload, dict) else None
    if isinstance(lists, dict) and len(lists) > 80:
        raise HTTPException(400, "Zu viele Listen.")
    _save_for(email, user_id, payload)
    return {"ok": True, "user_id": user_id, "state": payload}
