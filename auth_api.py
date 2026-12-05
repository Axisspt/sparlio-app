"""
Sparlio auth: per-user accounts on Supabase/Postgres (or local SQLite),
HMAC session tokens, Brevo/Resend email, dynamic public base URLs.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
import uuid
from typing import Any, Dict, Optional
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

import env_bootstrap  # noqa: F401 — load .env before DATABASE_URL read

router = APIRouter(prefix="/api/auth", tags=["auth"])

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
SQLITE_PATH = "sparlio_auth.db"

# Session signing secret (set SESSION_SECRET in production / Render)
_SESSION_SECRET = (os.getenv("SESSION_SECRET") or os.getenv("AUTH_SECRET") or "").strip()
if not _SESSION_SECRET:
    # Stable local fallback file so reload does not invalidate sessions mid-dev
    _secret_file = os.path.join(os.path.dirname(__file__) or ".", ".sparlio_session_secret")
    try:
        if os.path.exists(_secret_file):
            _SESSION_SECRET = open(_secret_file, "r", encoding="utf-8").read().strip()
        if not _SESSION_SECRET:
            _SESSION_SECRET = secrets.token_hex(32)
            with open(_secret_file, "w", encoding="utf-8") as fh:
                fh.write(_SESSION_SECRET)
    except Exception:
        _SESSION_SECRET = secrets.token_hex(32)

SESSION_TTL_SEC = int(os.getenv("SESSION_TTL_SEC") or str(60 * 60 * 24 * 30))  # 30 days


def get_conn():
    if DATABASE_URL.startswith("postgres"):
        import psycopg2

        return psycopg2.connect(DATABASE_URL)
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _is_pg() -> bool:
    return DATABASE_URL.startswith("postgres")


def db_exec(query: str, params: tuple = (), fetch: str = "none"):
    is_pg = _is_pg()
    q = query.replace("?", "%s") if is_pg else query
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(q, params)
    res = None
    if fetch == "one":
        row = cur.fetchone()
        if row is not None:
            cols = [d[0] for d in cur.description]
            res = dict(zip(cols, row))
    elif fetch == "all":
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description] if cur.description else []
        res = []
        for row in rows:
            res.append(row if isinstance(row, dict) else dict(zip(cols, row)))
    conn.commit()
    cur.close()
    conn.close()
    return res


def _ensure_column(cur, table: str, column: str, typedef: str) -> None:
    if _is_pg():
        cur.execute(
            f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {typedef}"
        )
    else:
        cols = {r[1] for r in cur.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {typedef}")


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            email TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            pass_hash TEXT NOT NULL,
            verified INTEGER DEFAULT 0,
            address TEXT DEFAULT '',
            otp_code TEXT DEFAULT '',
            otp_expires INTEGER DEFAULT 0,
            otp_purpose TEXT DEFAULT ''
        )
        """
    )
    _ensure_column(cur, "users", "user_id", "TEXT")
    _ensure_column(cur, "users", "stripe_customer_id", "TEXT")
    conn.commit()
    # Backfill user_id for legacy rows
    cur.execute("SELECT email, user_id FROM users")
    rows = cur.fetchall()
    for row in rows:
        email = row[0] if not isinstance(row, dict) else row["email"]
        uid = row[1] if not isinstance(row, dict) else row.get("user_id")
        if not uid:
            new_id = "usr_" + uuid.uuid5(uuid.NAMESPACE_URL, f"sparlio:{email}").hex[:16]
            if _is_pg():
                cur.execute("UPDATE users SET user_id = %s WHERE email = %s", (new_id, email))
            else:
                cur.execute("UPDATE users SET user_id = ? WHERE email = ?", (new_id, email))
    conn.commit()
    cur.close()
    conn.close()


init_db()


def public_base_url(request: Optional[Request] = None) -> str:
    """
    Dynamic app origin for emails + redirects:
    PUBLIC_BASE_URL → RENDER_EXTERNAL_URL → request Host → localhost:8765
    Never hardcode a single domain.
    """
    env_base = (os.getenv("PUBLIC_BASE_URL") or "").strip().rstrip("/")
    if env_base:
        return env_base
    render = (os.getenv("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")
    if render:
        return render
    if request is not None:
        host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").strip()
        if host:
            proto = (
                request.headers.get("x-forwarded-proto")
                or (request.url.scheme if request.url else None)
                or "http"
            )
            if "localhost" in host or host.startswith("127.0.0.1"):
                proto = "http"
            return f"{proto}://{host}".rstrip("/")
    return "http://127.0.0.1:8765"


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, hex_dk = stored.split("$", 1)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
        return hmac.compare_digest(dk.hex(), hex_dk)
    except Exception:
        return False


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def issue_session_token(*, user_id: str, email: str) -> str:
    exp = int(time.time()) + SESSION_TTL_SEC
    payload = f"{user_id}|{email}|{exp}".encode("utf-8")
    sig = hmac.new(_SESSION_SECRET.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return f"{_b64url(payload)}.{sig}"


def parse_session_token(token: str) -> Optional[Dict[str, Any]]:
    if not token or "." not in token:
        return None
    try:
        raw_payload, sig = token.rsplit(".", 1)
        payload = _b64url_decode(raw_payload)
        expect = hmac.new(_SESSION_SECRET.encode("utf-8"), payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expect, sig):
            return None
        user_id, email, exp_s = payload.decode("utf-8").split("|", 2)
        if int(time.time()) > int(exp_s):
            return None
        return {"user_id": user_id, "email": email.lower()}
    except Exception:
        return None


def extract_bearer(authorization: Optional[str] = None, x_sparlio_token: Optional[str] = None) -> str:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return (x_sparlio_token or "").strip()


def require_user(
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
) -> Dict[str, Any]:
    token = extract_bearer(authorization, x_sparlio_token)
    claims = parse_session_token(token)
    if not claims:
        raise HTTPException(status_code=401, detail="Anmeldung erforderlich.")
    user = db_exec(
        "SELECT email, name, address, user_id, stripe_customer_id, verified FROM users WHERE email = ?",
        (claims["email"],),
        fetch="one",
    )
    if not user or int(user.get("verified") or 0) != 1:
        raise HTTPException(status_code=401, detail="Anmeldung ungültig.")
    uid = (user.get("user_id") or "").strip() or claims["user_id"]
    return {
        "email": user["email"],
        "name": user["name"],
        "address": user.get("address") or "",
        "user_id": uid,
        "stripe_customer_id": user.get("stripe_customer_id") or "",
    }


def optional_user(
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
) -> Optional[Dict[str, Any]]:
    token = extract_bearer(authorization, x_sparlio_token)
    if not token:
        return None
    try:
        return require_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    except HTTPException:
        return None


def user_public(user_row: Dict[str, Any], token: Optional[str] = None) -> Dict[str, Any]:
    email = (user_row.get("email") or "").strip().lower()
    is_creator = False
    try:
        from services.persona import is_creator_email

        is_creator = is_creator_email(email)
    except Exception:
        is_creator = email == "sap.yubraj@gmail.com"
    out = {
        "name": user_row["name"],
        "email": user_row["email"],
        "address": user_row.get("address") or "",
        "user_id": user_row.get("user_id") or "",
        "is_creator": is_creator,
    }
    if token:
        out["token"] = token
    return out


async def send_email(to_email: str, subject: str, html_body: str, text_body: str):
    brevo_key = os.getenv("BREVO_API_KEY", "").strip()
    resend_key = os.getenv("RESEND_API_KEY", "").strip()
    sender_email = os.getenv("SENDER_EMAIL", "noreply@sparlio.app").strip()

    if brevo_key:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={"api-key": brevo_key, "Content-Type": "application/json"},
                json={
                    "sender": {"name": "sparlio.", "email": sender_email},
                    "to": [{"email": to_email}],
                    "subject": subject,
                    "htmlContent": html_body,
                    "textContent": text_body,
                },
            )
        return "brevo"

    if resend_key:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {resend_key}", "Content-Type": "application/json"},
                json={
                    "from": f"sparlio. <{sender_email}>",
                    "to": [to_email],
                    "subject": subject,
                    "html": html_body,
                    "text": text_body,
                },
            )
        return "resend"

    print(f"\n[SPARLIO EMAIL -> {to_email}] {subject}\n{text_body}\n", flush=True)
    return "console"


def _auth_links(base: str, email: str, purpose: str) -> Dict[str, str]:
    """Deep links that open Sparlio on the same host the request came from."""
    qemail = quote(email)
    if purpose == "verify":
        path = f"/?auth=verify&email={qemail}"
    else:
        path = f"/?auth=reset&email={qemail}"
    url = f"{base}{path}"
    return {"url": url, "path": path}


class SignupReq(BaseModel):
    name: str
    email: str
    password: str


class VerifyReq(BaseModel):
    email: str
    code: str


class LoginReq(BaseModel):
    email: str
    password: str


class ForgotReq(BaseModel):
    email: str


class ResetReq(BaseModel):
    email: str
    code: str
    new_password: str


class AddressReq(BaseModel):
    email: str = ""
    address: str


def _clip(s: str, n: int) -> str:
    return (s or "")[:n]


@router.post("/signup")
async def signup(req: SignupReq, request: Request):
    from services.audit_log import audit_log
    from services.auth_guard import enforce_signup
    from services.edge_metrics import metrics

    email = req.email.strip().lower()
    enforce_signup(request, email)
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(400, "Ungültige E-Mail-Adresse.")
    if len(req.password) < 6:
        raise HTTPException(400, "Passwort muss mindestens 6 Zeichen lang sein.")
    if len(req.password) > 200:
        raise HTTPException(400, "Passwort zu lang.")
    req.name = _clip(req.name.strip(), 120)

    code = f"{secrets.randbelow(900000) + 100000}"
    expires = int(time.time()) + 600
    p_hash = hash_password(req.password)
    user_id = "usr_" + uuid.uuid5(uuid.NAMESPACE_URL, f"sparlio:{email}").hex[:16]

    existing = db_exec("SELECT email, verified FROM users WHERE email = ?", (email,), fetch="one")
    if existing and int(existing["verified"] or 0) == 1:
        raise HTTPException(400, "Diese E-Mail ist bereits registriert.")

    if existing:
        db_exec(
            "UPDATE users SET name=?, pass_hash=?, otp_code=?, otp_expires=?, otp_purpose='verify', user_id=COALESCE(NULLIF(user_id,''), ?) WHERE email=?",
            (req.name.strip(), p_hash, code, expires, user_id, email),
        )
    else:
        db_exec(
            "INSERT INTO users (email, name, pass_hash, verified, otp_code, otp_expires, otp_purpose, user_id) VALUES (?, ?, ?, 0, ?, ?, 'verify', ?)",
            (email, req.name.strip(), p_hash, code, expires, user_id),
        )

    base = public_base_url(request)
    links = _auth_links(base, email, "verify")
    channel = await send_email(
        email,
        f"Dein sparlio. Bestätigungscode: {code}",
        (
            f"<h2>Willkommen bei sparlio., {req.name}!</h2>"
            f"<p>Dein 6-stelliger Bestätigungscode lautet:</p>"
            f"<h1 style='letter-spacing:4px'>{code}</h1>"
            f"<p>Gültig für 10 Minuten.</p>"
            f"<p><a href='{links['url']}'>sparlio. öffnen und Code eingeben</a></p>"
            f"<p style='font-size:12px;color:#64748b'>Link: {links['url']}</p>"
        ),
        (
            f"Hallo {req.name}, dein sparlio. Bestätigungscode lautet: {code} (10 Min. gültig).\n"
            f"App öffnen: {links['url']}"
        ),
    )
    metrics.incr("auth_signup")
    audit_log.record("signup", actor=email, outcome="ok", meta={"delivery": channel})
    return {"ok": True, "delivery": channel, "dev_hint": code if channel == "console" else None}


@router.post("/verify")
async def verify_email(req: VerifyReq, request: Request):
    from services.audit_log import audit_log
    from services.auth_guard import enforce_otp
    from services.edge_metrics import metrics

    email = req.email.strip().lower()
    enforce_otp(request, email)
    user = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if not user:
        metrics.incr("auth_otp_fail")
        raise HTTPException(404, "Konto nicht gefunden.")
    if user["otp_purpose"] != "verify" or user["otp_code"] != req.code.strip():
        metrics.incr("auth_otp_fail")
        audit_log.record("verify", actor=email, outcome="bad_code")
        raise HTTPException(400, "Falscher Bestätigungscode.")
    if int(time.time()) > int(user["otp_expires"]):
        metrics.incr("auth_otp_fail")
        raise HTTPException(400, "Code abgelaufen. Bitte neu anfordern.")

    uid = (user.get("user_id") or "").strip() or (
        "usr_" + uuid.uuid5(uuid.NAMESPACE_URL, f"sparlio:{email}").hex[:16]
    )
    db_exec(
        "UPDATE users SET verified=1, otp_code='', otp_expires=0, otp_purpose='', user_id=? WHERE email=?",
        (uid, email),
    )
    user["user_id"] = uid
    token = issue_session_token(user_id=uid, email=email)
    metrics.incr("auth_verify_ok")
    audit_log.record("verify", actor=email, outcome="ok")
    return {"ok": True, "user": user_public(user, token)}


@router.post("/login")
async def login(req: LoginReq, request: Request):
    from services.audit_log import audit_log
    from services.auth_guard import enforce_login
    from services.edge_metrics import metrics

    email = req.email.strip().lower()
    enforce_login(request, email)
    user = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if not user or not verify_password(req.password, user["pass_hash"]):
        metrics.incr("auth_login_fail")
        audit_log.record("login", actor=email, outcome="fail")
        raise HTTPException(401, "E-Mail oder Passwort falsch.")
    if int(user["verified"] or 0) != 1:
        raise HTTPException(403, "Bitte bestätige zuerst deine E-Mail-Adresse mit dem 6-stelligen Code.")
    uid = (user.get("user_id") or "").strip() or (
        "usr_" + uuid.uuid5(uuid.NAMESPACE_URL, f"sparlio:{email}").hex[:16]
    )
    if not (user.get("user_id") or "").strip():
        db_exec("UPDATE users SET user_id=? WHERE email=?", (uid, email))
        user["user_id"] = uid
    token = issue_session_token(user_id=uid, email=email)
    metrics.incr("auth_login_ok")
    audit_log.record("login", actor=email, outcome="ok")
    return {"ok": True, "user": user_public(user, token)}


@router.post("/forgot-password")
async def forgot_password(req: ForgotReq, request: Request):
    from services.audit_log import audit_log
    from services.auth_guard import enforce_forgot

    email = req.email.strip().lower()
    enforce_forgot(request, email)
    user = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if not user:
        # Optional uniform response to reduce email enumeration
        if (os.getenv("AUTH_UNIFORM_ERRORS") or "").strip().lower() in ("1", "true", "yes", "on"):
            audit_log.record("forgot", actor=email, outcome="unknown")
            return {"ok": True, "delivery": "queued"}
        raise HTTPException(404, "Kein Konto mit dieser E-Mail gefunden.")

    code = f"{secrets.randbelow(900000) + 100000}"
    expires = int(time.time()) + 600
    db_exec(
        "UPDATE users SET otp_code=?, otp_expires=?, otp_purpose='reset' WHERE email=?",
        (code, expires, email),
    )

    base = public_base_url(request)
    links = _auth_links(base, email, "reset")
    channel = await send_email(
        email,
        f"sparlio. Passwort zurücksetzen – Code: {code}",
        (
            f"<h2>Passwort zurücksetzen</h2>"
            f"<p>Dein Code zum Zurücksetzen deines sparlio.-Passworts:</p>"
            f"<h1 style='letter-spacing:4px'>{code}</h1>"
            f"<p>Gültig für 10 Minuten.</p>"
            f"<p><a href='{links['url']}'>sparlio. öffnen und Passwort zurücksetzen</a></p>"
        ),
        f"Dein sparlio. Reset-Code lautet: {code} (10 Min. gültig).\nApp: {links['url']}",
    )
    return {"ok": True, "delivery": channel, "dev_hint": code if channel == "console" else None}


@router.post("/reset-password")
async def reset_password(req: ResetReq, request: Request):
    from services.audit_log import audit_log
    from services.auth_guard import enforce_otp

    email = req.email.strip().lower()
    enforce_otp(request, email)
    if len(req.new_password) < 6:
        raise HTTPException(400, "Neues Passwort muss mindestens 6 Zeichen haben.")
    if len(req.new_password) > 200:
        raise HTTPException(400, "Passwort zu lang.")
    user = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if not user or user["otp_purpose"] != "reset" or user["otp_code"] != req.code.strip():
        audit_log.record("reset", actor=email, outcome="bad_code")
        raise HTTPException(400, "Ungültiger Reset-Code.")
    if int(time.time()) > int(user["otp_expires"]):
        raise HTTPException(400, "Reset-Code ist abgelaufen.")

    p_hash = hash_password(req.new_password)
    db_exec(
        "UPDATE users SET pass_hash=?, verified=1, otp_code='', otp_expires=0, otp_purpose='' WHERE email=?",
        (p_hash, email),
    )
    audit_log.record("reset", actor=email, outcome="ok")

    base = public_base_url(request)
    await send_email(
        email,
        "Sicherheitshinweis: Dein sparlio.-Passwort wurde geändert",
        (
            f"<h2>Passwort erfolgreich geändert</h2>"
            f"<p>Hallo {user['name']},</p>"
            f"<p>dein Passwort für <strong>{email}</strong> wurde gerade erfolgreich geändert.</p>"
            f"<p><a href='{base}/?auth=login'>Bei sparlio. anmelden</a></p>"
            f"<p>Falls du das nicht warst, setze dein Passwort bitte sofort zurück.</p>"
        ),
        f"Hallo {user['name']}, dein sparlio.-Passwort für {email} wurde gerade geändert. Anmelden: {base}/?auth=login",
    )
    return {"ok": True}


@router.post("/address")
async def save_address(
    req: AddressReq,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    user = require_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    addr = (req.address or "").strip()[:500]
    db_exec("UPDATE users SET address=? WHERE email=?", (addr, user["email"]))
    return {"ok": True}


@router.post("/logout")
async def logout(
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    """Additive logout acknowledgement — clients drop the token locally."""
    from services.audit_log import audit_log

    user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    if user:
        audit_log.record("logout", actor=user.get("email") or user.get("user_id") or "", outcome="ok")
    return {"ok": True}



@router.get("/me")
async def me(
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    user = require_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    return {"ok": True, "user": user}


def set_stripe_customer_id(email: str, customer_id: str) -> None:
    db_exec(
        "UPDATE users SET stripe_customer_id=? WHERE email=?",
        ((customer_id or "").strip(), email.strip().lower()),
    )
