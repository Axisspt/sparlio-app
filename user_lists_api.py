import os
import json
import sqlite3
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/user-lists", tags=["user-lists"])

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
SQLITE_PATH = "sparlio_auth.db"

def get_conn():
    if DATABASE_URL.startswith("postgres"):
        import psycopg2
        return psycopg2.connect(DATABASE_URL)
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_lists_table():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS user_lists (
            email TEXT PRIMARY KEY,
            lists_json TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    cur.close()
    conn.close()

init_lists_table()

class SaveListsReq(BaseModel):
    email: str
    lists_data: list

@router.get("/{email}")
async def get_user_lists(email: str):
    clean_email = email.strip().lower()
    is_pg = DATABASE_URL.startswith("postgres")
    q = "SELECT lists_json FROM user_lists WHERE email = ?"
    if is_pg:
        q = q.replace("?", "%s")

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(q, (clean_email,))
    row = cur.fetchone()
    cur.close()
    conn.close()

    if not row:
        return {"ok": True, "lists": []}
    raw = row[0] if not isinstance(row, dict) else row["lists_json"]
    try:
        parsed = json.loads(raw) if isinstance(raw, str) else raw
    except Exception:
        parsed = []
    return {"ok": True, "lists": parsed if isinstance(parsed, list) else []}

@router.post("/save")
async def save_user_lists(req: SaveListsReq):
    clean_email = req.email.strip().lower()
    if "@" not in clean_email:
        raise HTTPException(400, "Ungültige E-Mail-Adresse.")

    payload = json.dumps(req.lists_data, ensure_ascii=False)
    is_pg = DATABASE_URL.startswith("postgres")
    conn = get_conn()
    cur = conn.cursor()

    if is_pg:
        cur.execute("""
            INSERT INTO user_lists (email, lists_json, updated_at)
            VALUES (%s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (email) DO UPDATE
            SET lists_json = EXCLUDED.lists_json, updated_at = CURRENT_TIMESTAMP
        """, (clean_email, payload))
    else:
        cur.execute("""
            INSERT INTO user_lists (email, lists_json, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(email) DO UPDATE
            SET lists_json = excluded.lists_json, updated_at = CURRENT_TIMESTAMP
        """, (clean_email, payload))

    conn.commit()
    cur.close()
    conn.close()
    return {"ok": True}
