"""
Lightweight SQLite snapshot helper for admin DB (and optional auth DB).
Additive ops utility — does not alter runtime write paths.
"""
from __future__ import annotations

import logging
import shutil
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("sparlio.sqlite_backup")

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
BACKUP_DIR = DATA_DIR / "backups"


def _safe_copy(src: Path, dest: Path) -> Optional[Path]:
    if not src.exists() or not src.is_file():
        return None
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(src), str(dest))
    return dest


def create_snapshots(label: str = "") -> Dict[str, Any]:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    tag = (label or "auto").strip().replace(" ", "_")[:32] or "auto"
    out: List[Dict[str, Any]] = []
    targets = [
        (DATA_DIR / "admin.sqlite3", f"admin-{tag}-{stamp}.sqlite3"),
        (ROOT / "sparlio_auth.db", f"auth-{tag}-{stamp}.sqlite3"),
    ]
    for src, name in targets:
        try:
            dest = _safe_copy(src, BACKUP_DIR / name)
            if dest:
                out.append({"source": str(src.name), "path": str(dest), "bytes": dest.stat().st_size})
        except Exception as exc:
            logger.warning("backup failed for %s: %s", src, exc)
            out.append({"source": str(src.name), "error": str(exc)})
    return {"ok": True, "created": out, "dir": str(BACKUP_DIR)}


def latest_backup(kind: str = "admin") -> Optional[Path]:
    if not BACKUP_DIR.exists():
        return None
    prefix = "admin-" if kind != "auth" else "auth-"
    files = sorted(BACKUP_DIR.glob(f"{prefix}*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def list_backups(limit: int = 20) -> List[Dict[str, Any]]:
    if not BACKUP_DIR.exists():
        return []
    files = sorted(BACKUP_DIR.glob("*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True)
    rows = []
    for p in files[: max(1, min(100, limit))]:
        rows.append({"name": p.name, "bytes": p.stat().st_size, "mtime": p.stat().st_mtime})
    return rows
