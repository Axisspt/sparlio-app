"""
Internal ops endpoints — admin/cron only. Not used by the SPA frontend.
"""
from __future__ import annotations

import os
from typing import Optional

from fastapi import APIRouter, Header, HTTPException

from services.admin_store import admin_token_configured, require_admin_token
from services.sqlite_backup import create_snapshots, list_backups

router = APIRouter(prefix="/api/ops", tags=["ops"])


def _admin(x_admin_token: Optional[str]) -> None:
    if not admin_token_configured():
        raise HTTPException(status_code=503, detail="ADMIN_TOKEN is not set.")
    if not require_admin_token(x_admin_token):
        raise HTTPException(status_code=401, detail="Invalid or missing X-Admin-Token.")


def _cron_ok(x_cron_secret: Optional[str], x_admin_token: Optional[str]) -> None:
    cron = (os.getenv("CRON_SECRET") or "").strip()
    if cron and (x_cron_secret or "").strip() == cron:
        return
    _admin(x_admin_token)


@router.post("/backup")
async def ops_backup(
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
    x_cron_secret: Optional[str] = Header(None, alias="X-Cron-Secret"),
):
    _cron_ok(x_cron_secret, x_admin_token)
    return create_snapshots(label="ops")


@router.get("/backups")
async def ops_list_backups(
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
):
    _admin(x_admin_token)
    return {"ok": True, "items": list_backups(40)}


@router.post("/cron/backup")
async def cron_backup(
    x_cron_secret: Optional[str] = Header(None, alias="X-Cron-Secret"),
    x_admin_token: Optional[str] = Header(None, alias="X-Admin-Token"),
):
    """Render Cron Job target — set CRON_SECRET and send X-Cron-Secret."""
    _cron_ok(x_cron_secret, x_admin_token)
    return create_snapshots(label="cron")
