import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# Load .env before auth/lists/payments read DATABASE_URL
import env_bootstrap  # noqa: F401

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from pydantic import BaseModel

from config.logging_setup import configure_logging
from config.settings import settings
from config.validate_env import warn_env
from middleware.observability import ObservabilityMiddleware
from middleware.request_limits import RequestSizeLimitMiddleware
from middleware.security_headers import SecurityHeadersMiddleware
from recipes_api import router as recipes_router
from scan_api import router as scan_router
from auth_api import get_conn, optional_user, router as auth_router
from auth_oauth import router as auth_oauth_router
from transit_api import router as transit_router
from user_lists_api import router as user_lists_router
from payments_api import router as payments_router
from payment_api import router as checkout_demo_router
from support_api import router as support_router
from cheaper_api import router as cheaper_router
from routes.chat import router as chat_router
from routes.chat_stream import router as chat_stream_router
from routes.edge import router as edge_router
from routes.health import router as health_router
from routes.realtime import router as realtime_router
from routes.admin import router as admin_router
from routes.public_feedback import router as public_feedback_router
from routes.usability_test import router as usability_test_router
from routes.usability_report import router as usability_report_router
from routes.ops import router as ops_router
from routes.legacy_bridge import mount_legacy_if_enabled

# Creator/JARVIS desk is optional — present only when private overlay was merged at build.
def _creator_api_on() -> bool:
    try:
        from services.creator_gate import api_enabled

        return bool(api_enabled())
    except Exception:
        return False


def _creator_desk_path():
    try:
        from services.creator_gate import desk_path

        return desk_path()
    except Exception:
        return None


configure_logging()
app = FastAPI(title=settings.app_name)

# CORS: allow configured origins, plus the live Render host(s) for mobile browsers.
_cors_origins = list(settings.cors_origins or [])
for _origin in (
    "https://sparlio-app-1.onrender.com",
    "https://sparlio-app.onrender.com",
):
    if _origin not in _cors_origins and "*" not in _cors_origins:
        _cors_origins.append(_origin)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins if _cors_origins else ["*"],
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Additive edge middleware (does not change JSON contracts)
app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(ObservabilityMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestSizeLimitMiddleware)


@app.on_event("startup")
async def _log_ai_config_status() -> None:
    import ai_manager
    from services.db_schema import ensure_core_schema
    from services.http_pool import get_http_client

    warn_env()
    try:
        ensure_core_schema(get_conn)
    except Exception as exc:
        print(f"WARNING: db_schema ensure failed: {exc}")
    if (os.getenv("SPARLIO_BACKUP_ON_START") or "").strip().lower() in ("1", "true", "yes", "on"):
        try:
            from services.sqlite_backup import create_snapshots

            create_snapshots(label="startup")
            print("Sparlio backup: startup snapshot created")
        except Exception as exc:
            print(f"WARNING: startup backup failed: {exc}")
    get_http_client()  # warm shared outbound pool
    slots = ai_manager.configured_slots()
    active = [k for k, v in slots.items() if v]
    if active:
        print(f"Sparlio AI: provider slots ready → {', '.join(active)}")
    else:
        print(
            "WARNING: No AI provider keys set "
            "(GEMINI_API_KEY / GEMINI_API_KEY_2 / GROQ_API_KEY / …). "
            "Add at least one in the Render Environment tab and redeploy."
        )
    print(
        "Sparlio edge: HTTP pool + observability + rate limits + security headers + request size limits online"
    )


@app.on_event("shutdown")
async def _close_http_pool() -> None:
    from services.http_pool import close_http_client

    await close_http_client()


app.include_router(health_router)
app.include_router(recipes_router)
app.include_router(scan_router)
app.include_router(auth_router)
app.include_router(auth_oauth_router)
app.include_router(transit_router)
app.include_router(user_lists_router)
app.include_router(payments_router)
app.include_router(checkout_demo_router)
app.include_router(support_router)
app.include_router(cheaper_router)
app.include_router(chat_router)
app.include_router(chat_stream_router)  # additive SSE — old /api/chat unchanged
app.include_router(edge_router)
app.include_router(realtime_router)  # additive live public data fabric
app.include_router(admin_router)  # Admin & Feedback Portal API
app.include_router(public_feedback_router)  # public tester feedback → admin_store
app.include_router(usability_test_router)  # usability survey → creator inbox
app.include_router(usability_report_router)  # live aggregate report from submitted surveys
app.include_router(ops_router)  # cron/admin ops (backup)

# Creator Ops — local-only private suite (folder creator-ops/). Absent on Render clones.
import sys as _sys

_CREATOR_OPS_SERVER = Path(__file__).resolve().parent / "creator-ops" / "server"
if _CREATOR_OPS_SERVER.is_dir():
    if str(_CREATOR_OPS_SERVER) not in _sys.path:
        _sys.path.insert(0, str(_CREATOR_OPS_SERVER))
    try:
        from creator_ops import router as creator_ops_router  # noqa: E402

        app.include_router(creator_ops_router)
        print("Sparlio Creator Ops: local suite mounted")
    except Exception as _creator_exc:
        print(f"WARNING: Creator Ops not mounted: {_creator_exc}")

# Internal ops desk — mounted ONLY when CREATOR_* secrets exist in env (Render).
# Clones without those env vars never get the routes (404).
if _creator_api_on():
    from routes.creator import router as creator_router

    app.include_router(creator_router)

# Optional isolated legacy automation/routines (SPARLIO_LEGACY_ROUTINES=1)
mount_legacy_if_enabled(app)

_STATIC_DIR = Path(__file__).resolve().parent / "static"
_STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

_CREATOR_OPS_STATIC = Path(__file__).resolve().parent / "creator-ops" / "static"
if _CREATOR_OPS_STATIC.is_dir():
    app.mount(
        "/creator-ops/static",
        StaticFiles(directory=str(_CREATOR_OPS_STATIC)),
        name="creator_ops_static",
    )

# Ensure local orders table exists when DATABASE_URL is not Postgres (Supabase uses SQL Editor).
try:
    from payments_api import ensure_orders_table_local

    ensure_orders_table_local()
except Exception:
    pass
try:
    from payment_api import ensure_demo_orders_table

    ensure_demo_orders_table()
except Exception:
    pass
try:
    from support_api import ensure_support_tables

    ensure_support_tables()
except Exception:
    pass

@app.get("/")
async def home():
    return FileResponse(str(Path(__file__).resolve().parent / "index.html"), media_type="text/html")


def _usability_target(request: Request) -> str:
    from auth_api import public_base_url

    return public_base_url(request).rstrip("/") + "/usability"


def _report_target(request: Request) -> str:
    from auth_api import public_base_url

    return public_base_url(request).rstrip("/") + "/usability-report"


def _qr_svg(target: str) -> bytes:
    import io

    import segno

    buf = io.BytesIO()
    segno.make(target, error="m").save(
        buf,
        kind="svg",
        scale=8,
        border=2,
        xmldecl=False,
        dark="#163020",
    )
    return buf.getvalue()


@app.get("/usability")
@app.get("/usability/")
async def serve_usability_link():
    """Same app page as /. The usability sheet opens from the link script."""
    return FileResponse(str(Path(__file__).resolve().parent / "index.html"), media_type="text/html")


@app.get("/usability-qr.svg")
async def serve_usability_qr_svg(request: Request):
    return Response(content=_qr_svg(_usability_target(request)), media_type="image/svg+xml")


@app.get("/usability-report-qr.svg")
async def serve_usability_report_qr_svg(request: Request):
    return Response(content=_qr_svg(_report_target(request)), media_type="image/svg+xml")


@app.get("/usability-qr")
@app.get("/usability-qr/")
async def serve_usability_qr(request: Request):
    from html import escape

    page = (Path(__file__).resolve().parent / "templates" / "usability-qr.html").read_text(encoding="utf-8")
    target = escape(_usability_target(request), quote=True)
    return HTMLResponse(page.replace("{{USABILITY_LINK}}", target))


@app.get("/usability-report-qr")
@app.get("/usability-report-qr/")
async def serve_usability_report_qr(request: Request):
    from html import escape

    page = (Path(__file__).resolve().parent / "templates" / "usability-report-qr.html").read_text(encoding="utf-8")
    target = escape(_report_target(request), quote=True)
    return HTMLResponse(page.replace("{{REPORT_LINK}}", target))


@app.get("/usability-links")
@app.get("/usability-links/")
async def serve_usability_links(request: Request):
    from html import escape

    page = (Path(__file__).resolve().parent / "templates" / "usability-links.html").read_text(encoding="utf-8")
    page = page.replace("{{USABILITY_LINK}}", escape(_usability_target(request), quote=True))
    page = page.replace("{{REPORT_LINK}}", escape(_report_target(request), quote=True))
    return HTMLResponse(page)


@app.get("/usability-report")
@app.get("/usability-report/")
async def serve_usability_report():
    page = Path(__file__).resolve().parent / "templates" / "usability-report.html"
    return FileResponse(str(page), media_type="text/html")

@app.get("/help.html")
async def serve_help():
    return FileResponse(str(Path(__file__).resolve().parent / "help.html"), media_type="text/html")


@app.get("/inquiry.html")
@app.get("/inquiry")
async def serve_inquiry_chat():
    return FileResponse(
        str(Path(__file__).resolve().parent / "inquiry.html"),
        media_type="text/html",
    )


@app.get("/admin")
@app.get("/admin.html")
async def serve_admin():
    return FileResponse(str(Path(__file__).resolve().parent / "admin.html"), media_type="text/html")


@app.get("/ops")
@app.get("/creator-ops")
@app.get("/creator-ops.html")
async def serve_creator_ops():
    """Creator Ops UI — local-only; 404 when creator-ops/ is not present (e.g. Render)."""
    index = Path(__file__).resolve().parent / "creator-ops" / "index.html"
    if not index.is_file():
        from fastapi import HTTPException

        raise HTTPException(404, "Creator Ops is local-only.")
    return FileResponse(str(index), media_type="text/html")


def _mount_internal_desk() -> None:
    """Private desk UI + assets under secret path; absent when env secrets missing."""
    path = _creator_desk_path()
    if not path:
        return
    desk_dir = Path(__file__).resolve().parent / "_internal" / "desk"
    index = desk_dir / "index.html"
    if not index.is_file():
        return

    from fastapi import HTTPException

    @app.get(path, include_in_schema=False)
    @app.get(path + "/", include_in_schema=False)
    async def _serve_internal_desk():
        return FileResponse(str(index), media_type="text/html")

    @app.get(path + "/a/{asset}", include_in_schema=False)
    async def _serve_internal_desk_asset(asset: str):
        allowed = {"desk.js": "desk.js", "desk.css": "desk.css"}
        name = allowed.get(asset)
        if not name:
            raise HTTPException(status_code=404)
        fp = desk_dir / name
        if not fp.is_file():
            raise HTTPException(status_code=404)
        media = "application/javascript" if name.endswith(".js") else "text/css"
        return FileResponse(str(fp), media_type=media)

    # Obvious legacy paths stay 404 on purpose
    @app.get("/creator", include_in_schema=False)
    @app.get("/creator.html", include_in_schema=False)
    async def _creator_gone():
        raise HTTPException(status_code=404)

    try:
        print(f"Sparlio internal desk: enabled at {path}")
    except Exception:
        pass


_mount_internal_desk()

@app.get("/manifest.json")
async def serve_manifest():
    return FileResponse("manifest.json", media_type="application/manifest+json")

@app.get("/auth_widget.js")
async def serve_auth_widget():
    return FileResponse("auth_widget.js", media_type="application/javascript")

@app.get("/camera_scanner.js")
async def serve_camera_scanner():
    return FileResponse("camera_scanner.js", media_type="application/javascript")

@app.get("/delivery_address.js")
async def serve_delivery_address():
    return FileResponse("delivery_address.js", media_type="application/javascript")

@app.get("/transit_helper.js")
async def serve_transit_helper():
    return FileResponse("transit_helper.js", media_type="application/javascript")

@app.get("/location_picker.js")
async def serve_location_picker():
    return FileResponse("location_picker.js", media_type="application/javascript")

@app.get("/cloud_lists_sync.js")
async def serve_cloud_lists_sync():
    return FileResponse("cloud_lists_sync.js", media_type="application/javascript")

# --- SPARLIO ABOUT & LEGAL ROUTES ---
from fastapi.responses import FileResponse as _SparlioFileResponse
from pathlib import Path as _SparlioPath

_SPARLIO_BASE_DIR = _SparlioPath(__file__).resolve().parent

@app.get("/about.html")
def _serve_about_html():
    return _SparlioFileResponse(_SPARLIO_BASE_DIR / "about.html")

@app.get("/about_button.js")
def _serve_about_button_js():
    return _SparlioFileResponse(_SPARLIO_BASE_DIR / "about_button.js", media_type="application/javascript")

@app.get("/impressum.html")
def _serve_impressum_html():
    return _SparlioFileResponse(_SPARLIO_BASE_DIR / "impressum.html")

@app.get("/datenschutz.html")
def _serve_datenschutz_html():
    return _SparlioFileResponse(_SPARLIO_BASE_DIR / "datenschutz.html")

@app.get("/nutzungsbedingungen.html")
def _serve_nutzungsbedingungen_html():
    return _SparlioFileResponse(_SPARLIO_BASE_DIR / "nutzungsbedingungen.html")

# --- Per-user location persistence (no shared global row across concurrent users) ---
def _ensure_user_locations_table():
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS user_locations (
                user_id TEXT PRIMARY KEY,
                label TEXT NOT NULL DEFAULT '',
                city TEXT NOT NULL DEFAULT '',
                country_code TEXT NOT NULL DEFAULT '',
                lat DOUBLE PRECISION NOT NULL,
                lon DOUBLE PRECISION NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
        cur.close()
    finally:
        conn.close()


try:
    _ensure_user_locations_table()
except Exception:
    pass


class LocationIn(BaseModel):
    label: str = ""
    city: str = ""
    countryCode: str = ""
    lat: float
    lon: float


def _location_payload(row):
    if row is None:
        return {"label": None, "city": None, "countryCode": None, "lat": None, "lon": None}
    if isinstance(row, dict):
        return {
            "label": row.get("label"),
            "city": row.get("city"),
            "countryCode": row.get("country_code"),
            "lat": row.get("lat"),
            "lon": row.get("lon"),
        }
    return {
        "label": row["label"],
        "city": row["city"],
        "countryCode": row["country_code"],
        "lat": row["lat"],
        "lon": row["lon"],
    }


@app.get("/api/location")
def get_saved_location(
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    """Return only the authenticated user's location — never a shared global row."""
    user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    if not user:
        return _location_payload(None)
    _ensure_user_locations_table()
    is_pg = (os.getenv("DATABASE_URL") or "").startswith("postgres")
    q = "SELECT * FROM user_locations WHERE user_id = ?"
    if is_pg:
        q = q.replace("?", "%s")
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(q, (user["user_id"],))
        row = cur.fetchone()
        if row is not None and not isinstance(row, dict):
            cols = [d[0] for d in cur.description]
            row = dict(zip(cols, row))
        cur.close()
        return _location_payload(row)
    finally:
        conn.close()


@app.post("/api/location")
def save_saved_location(
    body: LocationIn,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    """Persist location only for the authenticated user (guest locations stay in localStorage)."""
    user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    if not user:
        # No shared write — clients keep guest location in localStorage only
        return {
            "label": body.label.strip(),
            "city": body.city.strip(),
            "countryCode": (body.countryCode or "").strip().lower(),
            "lat": body.lat,
            "lon": body.lon,
        }
    _ensure_user_locations_table()
    is_pg = (os.getenv("DATABASE_URL") or "").startswith("postgres")
    now = datetime.now(timezone.utc).isoformat()
    conn = get_conn()
    try:
        cur = conn.cursor()
        if is_pg:
            cur.execute(
                """
                INSERT INTO user_locations (user_id, label, city, country_code, lat, lon, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (user_id) DO UPDATE SET
                    label = EXCLUDED.label,
                    city = EXCLUDED.city,
                    country_code = EXCLUDED.country_code,
                    lat = EXCLUDED.lat,
                    lon = EXCLUDED.lon,
                    updated_at = EXCLUDED.updated_at
                """,
                (
                    user["user_id"],
                    body.label.strip(),
                    body.city.strip(),
                    (body.countryCode or "").strip().lower(),
                    body.lat,
                    body.lon,
                    now,
                ),
            )
        else:
            cur.execute(
                """
                INSERT INTO user_locations (user_id, label, city, country_code, lat, lon, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    label = excluded.label,
                    city = excluded.city,
                    country_code = excluded.country_code,
                    lat = excluded.lat,
                    lon = excluded.lon,
                    updated_at = excluded.updated_at
                """,
                (
                    user["user_id"],
                    body.label.strip(),
                    body.city.strip(),
                    (body.countryCode or "").strip().lower(),
                    body.lat,
                    body.lon,
                    now,
                ),
            )
        conn.commit()
        q = "SELECT * FROM user_locations WHERE user_id = ?"
        if is_pg:
            q = q.replace("?", "%s")
        cur.execute(q, (user["user_id"],))
        row = cur.fetchone()
        if row is not None and not isinstance(row, dict):
            cols = [d[0] for d in cur.description]
            row = dict(zip(cols, row))
        cur.close()
        return _location_payload(row)
    finally:
        conn.close()
