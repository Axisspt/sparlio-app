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
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Cookie, Header, HTTPException, Request, Response
from pydantic import BaseModel

import env_bootstrap  # noqa: F401 — load .env before DATABASE_URL read

router = APIRouter(prefix="/api/auth", tags=["auth"])
ALLOW_DEV_HINT = os.getenv("ALLOW_DEV_HINT", "").lower() in ("1", "true")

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


MIN_PASSWORD_LEN = 8
SESSION_COOKIE = "sparlio_session"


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
    _ensure_column(cur, "users", "google_sub", "TEXT")
    _ensure_column(cur, "users", "apple_sub", "TEXT")
    _ensure_column(cur, "users", "auth_providers", "TEXT")
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS revoked_sessions (
            token_hash TEXT PRIMARY KEY,
            expires INTEGER NOT NULL
        )
        """
    )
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


def hash_otp(code: str) -> str:
    salt = secrets.token_hex(8)
    digest = hashlib.sha256(f"{salt}:{code.strip()}".encode("utf-8")).hexdigest()
    return f"{salt}${digest}"


def verify_otp(code: str, stored: str) -> bool:
    raw = (code or "").strip()
    stored = (stored or "").strip()
    if not raw or not stored:
        return False
    # Legacy plaintext OTP (pre-hash) — accept once during transition
    if "$" not in stored:
        return hmac.compare_digest(stored, raw)
    try:
        salt, digest = stored.split("$", 1)
        expect = hashlib.sha256(f"{salt}:{raw}".encode("utf-8")).hexdigest()
        return hmac.compare_digest(expect, digest)
    except Exception:
        return False


def _token_fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def revoke_session_token(token: str) -> None:
    token = (token or "").strip()
    if not token:
        return
    exp = int(time.time()) + SESSION_TTL_SEC
    try:
        raw_payload = token.rsplit(".", 1)[0]
        payload = _b64url_decode(raw_payload)
        exp = int(payload.decode("utf-8").split("|", 2)[2])
    except Exception:
        pass
    if _is_pg():
        db_exec(
            "INSERT INTO revoked_sessions (token_hash, expires) VALUES (?, ?) ON CONFLICT (token_hash) DO NOTHING",
            (_token_fingerprint(token), exp),
        )
    else:
        db_exec(
            "INSERT OR IGNORE INTO revoked_sessions (token_hash, expires) VALUES (?, ?)",
            (_token_fingerprint(token), exp),
        )


def is_token_revoked(token: str) -> bool:
    row = db_exec(
        "SELECT expires FROM revoked_sessions WHERE token_hash = ?",
        (_token_fingerprint(token),),
        fetch="one",
    )
    if not row:
        return False
    if int(time.time()) > int(row.get("expires") or 0):
        db_exec("DELETE FROM revoked_sessions WHERE token_hash = ?", (_token_fingerprint(token),))
        return False
    return True


def _password_ok(password: str) -> Optional[str]:
    if len(password) < MIN_PASSWORD_LEN:
        return f"Passwort muss mindestens {MIN_PASSWORD_LEN} Zeichen lang sein."
    if len(password) > 200:
        return "Passwort zu lang."
    return None


def _set_session_cookie(response: Response, token: str) -> None:
    secure = (os.getenv("RENDER") or "").strip() != "" or (
        os.getenv("SESSION_COOKIE_SECURE") or ""
    ).strip().lower() in ("1", "true", "yes", "on")
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=SESSION_TTL_SEC,
        secure=secure,
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")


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


def parse_session_token(token: str, *, check_revoked: bool = True) -> Optional[Dict[str, Any]]:
    if not token or "." not in token:
        return None
    try:
        if check_revoked and is_token_revoked(token):
            return None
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


def extract_bearer(
    authorization: Optional[str] = None,
    x_sparlio_token: Optional[str] = None,
    cookie_token: Optional[str] = None,
) -> str:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    header_tok = (x_sparlio_token or "").strip()
    if header_tok:
        return header_tok
    return (cookie_token or "").strip()


def _cookie_str(value: Any) -> Optional[str]:
    """FastAPI Cookie defaults are FieldInfo when called outside Depends — ignore those."""
    return value if isinstance(value, str) and value.strip() else None


def require_user(
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
    sparlio_session: Optional[str] = Cookie(None, alias=SESSION_COOKIE),
) -> Dict[str, Any]:
    token = extract_bearer(authorization, x_sparlio_token, _cookie_str(sparlio_session))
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
    try:
        from creator_moderation import creator_moderation
        from services.persona import is_creator_email as _is_creator

        email_l = (user.get("email") or "").strip().lower()
        if email_l and not _is_creator(email_l):
            mod = creator_moderation.get_user(email_l)
            if (mod.get("status") or "") == "banned":
                raise HTTPException(
                    status_code=403,
                    detail=mod.get("note") or "Dieses Konto wurde gesperrt.",
                )
    except HTTPException:
        raise
    except Exception:
        pass
    uid = (user.get("user_id") or "").strip() or claims["user_id"]
    return {
        "email": user["email"],
        "name": user["name"],
        "address": user.get("address") or "",
        "user_id": uid,
        "stripe_customer_id": user.get("stripe_customer_id") or "",
        "token": token,
    }


def optional_user(
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
    sparlio_session: Optional[str] = Cookie(None, alias=SESSION_COOKIE),
) -> Optional[Dict[str, Any]]:
    token = extract_bearer(authorization, x_sparlio_token, _cookie_str(sparlio_session))
    if not token:
        return None
    try:
        return require_user(
            authorization=authorization,
            x_sparlio_token=x_sparlio_token,
            sparlio_session=_cookie_str(sparlio_session),
        )
    except HTTPException:
        return None


def user_public(user_row: Dict[str, Any], token: Optional[str] = None) -> Dict[str, Any]:
    email = (user_row.get("email") or "").strip().lower()
    is_creator = False
    try:
        from services.persona import is_creator_email

        is_creator = is_creator_email(email)
    except Exception:
        is_creator = False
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


async def send_email(
    to_email: str,
    subject: str,
    html_body: str,
    text_body: str,
    attachments: Optional[List[Dict[str, str]]] = None,
):
    """Send email via Brevo/Resend. Optional attachments: [{name, content(base64), contentType?}]."""
    brevo_key = os.getenv("BREVO_API_KEY", "").strip()
    resend_key = os.getenv("RESEND_API_KEY", "").strip()
    sender_email = os.getenv("SENDER_EMAIL", "noreply@sparlio.app").strip()
    atts = list(attachments or [])

    if brevo_key:
        payload: Dict[str, Any] = {
            "sender": {"name": "sparlio.", "email": sender_email},
            "to": [{"email": to_email}],
            "subject": subject,
            "htmlContent": html_body,
            "textContent": text_body,
        }
        if atts:
            payload["attachment"] = [
                {
                    "name": (a.get("name") or "attachment.bin")[:180],
                    "content": a.get("content") or "",
                }
                for a in atts
                if a.get("content")
            ]
        async with httpx.AsyncClient(timeout=30.0) as client:
            await client.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={"api-key": brevo_key, "Content-Type": "application/json"},
                json=payload,
            )
        return "brevo"

    if resend_key:
        payload_r: Dict[str, Any] = {
            "from": f"sparlio. <{sender_email}>",
            "to": [to_email],
            "subject": subject,
            "html": html_body,
            "text": text_body,
        }
        if atts:
            payload_r["attachments"] = [
                {
                    "filename": (a.get("name") or "attachment.bin")[:180],
                    "content": a.get("content") or "",
                }
                for a in atts
                if a.get("content")
            ]
        async with httpx.AsyncClient(timeout=30.0) as client:
            await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {resend_key}", "Content-Type": "application/json"},
                json=payload_r,
            )
        return "resend"

    print(f"\n[SPARLIO EMAIL -> {to_email}] {subject}\n{text_body}\n", flush=True)
    if atts:
        print(f"[SPARLIO EMAIL attachments: {len(atts)}]", flush=True)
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


class ChangePasswordReq(BaseModel):
    email: str
    old_password: str
    new_password: str


class AddressReq(BaseModel):
    email: str = ""
    address: str


class ResendReq(BaseModel):
    email: str
    purpose: str = "verify"  # verify | reset


def _clip(s: str, n: int) -> str:
    return (s or "")[:n]


def _uniform_forgot() -> bool:
    raw = (os.getenv("AUTH_UNIFORM_ERRORS") or "1").strip().lower()
    return raw in ("1", "true", "yes", "on")


async def _send_otp_mail(
    *,
    request: Request,
    email: str,
    name: str,
    code: str,
    purpose: str,
) -> str:
    base = public_base_url(request)
    links = _auth_links(base, email, "verify" if purpose == "verify" else "reset")
    if purpose == "verify":
        return await send_email(
            email,
            f"Dein sparlio. Bestätigungscode: {code}",
            (
                f"<h2>Willkommen bei sparlio., {name}!</h2>"
                f"<p>Dein 6-stelliger Bestätigungscode lautet:</p>"
                f"<h1 style='letter-spacing:4px'>{code}</h1>"
                f"<p>Gültig für 10 Minuten.</p>"
                f"<p><a href='{links['url']}'>sparlio. öffnen und Code eingeben</a></p>"
            ),
            (
                f"Hallo {name}, dein sparlio. Bestätigungscode lautet: {code} (10 Min. gültig).\n"
                f"App öffnen: {links['url']}"
            ),
        )
    return await send_email(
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


@router.post("/signup")
async def signup(req: SignupReq, request: Request):
    from services.audit_log import audit_log
    from services.auth_guard import enforce_signup
    from services.edge_metrics import metrics

    email = req.email.strip().lower()
    enforce_signup(request, email)
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(400, "Ungültige E-Mail-Adresse.")
    bad = _password_ok(req.password)
    if bad:
        raise HTTPException(400, bad)
    req.name = _clip(req.name.strip(), 120) or email.split("@")[0]

    code = f"{secrets.randbelow(900000) + 100000}"
    expires = int(time.time()) + 600
    otp_hash = hash_otp(code)
    p_hash = hash_password(req.password)
    user_id = "usr_" + uuid.uuid5(uuid.NAMESPACE_URL, f"sparlio:{email}").hex[:16]

    existing = db_exec("SELECT email, verified FROM users WHERE email = ?", (email,), fetch="one")
    if existing and int(existing["verified"] or 0) == 1:
        raise HTTPException(400, "Diese E-Mail ist bereits registriert.")

    if existing:
        db_exec(
            "UPDATE users SET name=?, pass_hash=?, otp_code=?, otp_expires=?, otp_purpose='verify', user_id=COALESCE(NULLIF(user_id,''), ?) WHERE email=?",
            (req.name.strip(), p_hash, otp_hash, expires, user_id, email),
        )
    else:
        db_exec(
            "INSERT INTO users (email, name, pass_hash, verified, otp_code, otp_expires, otp_purpose, user_id) VALUES (?, ?, ?, 0, ?, ?, 'verify', ?)",
            (email, req.name.strip(), p_hash, otp_hash, expires, user_id),
        )

    channel = await _send_otp_mail(
        request=request, email=email, name=req.name.strip(), code=code, purpose="verify"
    )
    metrics.incr("auth_signup")
    audit_log.record("signup", actor=email, outcome="ok", meta={"delivery": channel})
    return {
        "ok": True,
        "delivery": channel,
        "next": "verify",
        "dev_hint": code if (channel == "console" and ALLOW_DEV_HINT) else None,
    }


@router.post("/verify")
async def verify_email(req: VerifyReq, request: Request, response: Response):
    from services.audit_log import audit_log
    from services.auth_guard import enforce_otp
    from services.edge_metrics import metrics

    email = req.email.strip().lower()
    enforce_otp(request, email)
    user = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if not user:
        metrics.incr("auth_otp_fail")
        raise HTTPException(404, "Konto nicht gefunden.")
    if user["otp_purpose"] != "verify" or not verify_otp(req.code, user.get("otp_code") or ""):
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
    _set_session_cookie(response, token)
    metrics.incr("auth_verify_ok")
    audit_log.record("verify", actor=email, outcome="ok")
    return {"ok": True, "user": user_public(user, token)}


@router.post("/login")
async def login(req: LoginReq, request: Request, response: Response):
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
        raise HTTPException(
            403,
            "Bitte bestätige zuerst deine E-Mail-Adresse mit dem 6-stelligen Code.",
        )
    try:
        from creator_moderation import creator_moderation
        from services.persona import is_creator_email as _is_creator

        if email and not _is_creator(email):
            mod = creator_moderation.get_user(email)
            if (mod.get("status") or "") == "banned":
                raise HTTPException(
                    403,
                    mod.get("note") or "Dieses Konto wurde gesperrt.",
                )
    except HTTPException:
        raise
    except Exception:
        pass
    uid = (user.get("user_id") or "").strip() or (
        "usr_" + uuid.uuid5(uuid.NAMESPACE_URL, f"sparlio:{email}").hex[:16]
    )
    if not (user.get("user_id") or "").strip():
        db_exec("UPDATE users SET user_id=? WHERE email=?", (uid, email))
        user["user_id"] = uid
    token = issue_session_token(user_id=uid, email=email)
    _set_session_cookie(response, token)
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
        audit_log.record("forgot", actor=email, outcome="unknown")
        if _uniform_forgot():
            return {"ok": True, "delivery": "queued", "next": "reset"}
        raise HTTPException(404, "Kein Konto mit dieser E-Mail gefunden.")

    code = f"{secrets.randbelow(900000) + 100000}"
    expires = int(time.time()) + 600
    db_exec(
        "UPDATE users SET otp_code=?, otp_expires=?, otp_purpose='reset' WHERE email=?",
        (hash_otp(code), expires, email),
    )

    channel = await _send_otp_mail(
        request=request,
        email=email,
        name=user.get("name") or email.split("@")[0],
        code=code,
        purpose="reset",
    )
    return {
        "ok": True,
        "delivery": channel,
        "next": "reset",
        "dev_hint": code if channel == "console" else None,
    }


@router.post("/resend-code")
async def resend_code(req: ResendReq, request: Request):
    from services.audit_log import audit_log
    from services.auth_guard import enforce_otp

    email = req.email.strip().lower()
    purpose = (req.purpose or "verify").strip().lower()
    if purpose not in ("verify", "reset"):
        raise HTTPException(400, "Ungültiger Zweck.")
    enforce_otp(request, email)
    user = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if not user:
        if purpose == "reset" and _uniform_forgot():
            return {"ok": True, "delivery": "queued"}
        raise HTTPException(404, "Konto nicht gefunden.")
    if purpose == "verify" and int(user.get("verified") or 0) == 1:
        raise HTTPException(400, "E-Mail ist bereits bestätigt. Bitte anmelden.")

    code = f"{secrets.randbelow(900000) + 100000}"
    expires = int(time.time()) + 600
    db_exec(
        "UPDATE users SET otp_code=?, otp_expires=?, otp_purpose=? WHERE email=?",
        (hash_otp(code), expires, purpose, email),
    )
    channel = await _send_otp_mail(
        request=request,
        email=email,
        name=user.get("name") or email.split("@")[0],
        code=code,
        purpose=purpose,
    )
    audit_log.record("resend", actor=email, outcome="ok", meta={"purpose": purpose})
    return {
        "ok": True,
        "delivery": channel,
        "next": purpose,
        "dev_hint": code if channel == "console" else None,
    }


@router.post("/reset-password")
async def reset_password(req: ResetReq, request: Request, response: Response):
    from services.audit_log import audit_log
    from services.auth_guard import enforce_otp

    email = req.email.strip().lower()
    enforce_otp(request, email)
    bad = _password_ok(req.new_password)
    if bad:
        raise HTTPException(400, bad)
    user = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if (
        not user
        or user["otp_purpose"] != "reset"
        or not verify_otp(req.code, user.get("otp_code") or "")
    ):
        audit_log.record("reset", actor=email, outcome="bad_code")
        raise HTTPException(400, "Ungültiger Reset-Code.")
    if int(time.time()) > int(user["otp_expires"]):
        raise HTTPException(400, "Reset-Code ist abgelaufen.")

    p_hash = hash_password(req.new_password)
    uid = (user.get("user_id") or "").strip() or (
        "usr_" + uuid.uuid5(uuid.NAMESPACE_URL, f"sparlio:{email}").hex[:16]
    )
    db_exec(
        "UPDATE users SET pass_hash=?, verified=1, otp_code='', otp_expires=0, otp_purpose='', user_id=? WHERE email=?",
        (p_hash, uid, email),
    )
    user["user_id"] = uid
    token = issue_session_token(user_id=uid, email=email)
    _set_session_cookie(response, token)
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
    return {"ok": True, "user": user_public(user, token)}


@router.post("/change-password")
async def change_password(req: ChangePasswordReq, request: Request, response: Response):
    """Change password when the user still knows the old one (Postgres/SQLite users table)."""
    from services.audit_log import audit_log
    from services.auth_guard import enforce_login

    email = req.email.strip().lower()
    enforce_login(request, email)
    bad = _password_ok(req.new_password)
    if bad:
        raise HTTPException(400, bad)
    if (req.old_password or "") == (req.new_password or ""):
        raise HTTPException(400, "Neues Passwort muss sich vom alten unterscheiden.")

    user = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if not user or not verify_password(req.old_password, user.get("pass_hash") or ""):
        audit_log.record("change_password", actor=email, outcome="fail")
        raise HTTPException(401, "E-Mail oder aktuelles Passwort falsch.")

    p_hash = hash_password(req.new_password)
    uid = (user.get("user_id") or "").strip() or (
        "usr_" + uuid.uuid5(uuid.NAMESPACE_URL, f"sparlio:{email}").hex[:16]
    )
    db_exec(
        "UPDATE users SET pass_hash=?, verified=1, user_id=? WHERE email=?",
        (p_hash, uid, email),
    )
    user["user_id"] = uid
    token = issue_session_token(user_id=uid, email=email)
    _set_session_cookie(response, token)
    audit_log.record("change_password", actor=email, outcome="ok")

    try:
        base = public_base_url(request)
        await send_email(
            email,
            "Sicherheitshinweis: Dein sparlio.-Passwort wurde geändert",
            (
                f"<h2>Passwort geändert</h2>"
                f"<p>Hallo {user.get('name') or email},</p>"
                f"<p>dein Passwort für <strong>{email}</strong> wurde erfolgreich geändert.</p>"
                f"<p><a href='{base}/?auth=login'>Bei sparlio. anmelden</a></p>"
            ),
            f"Hallo, dein sparlio.-Passwort für {email} wurde geändert.",
        )
    except Exception:
        pass

    return {"ok": True, "user": user_public(user, token)}


@router.post("/address")
async def save_address(
    req: AddressReq,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
    sparlio_session: Optional[str] = Cookie(None, alias=SESSION_COOKIE),
):
    user = require_user(
        authorization=authorization,
        x_sparlio_token=x_sparlio_token,
        sparlio_session=sparlio_session,
    )
    addr = (req.address or "").strip()[:500]
    db_exec("UPDATE users SET address=? WHERE email=?", (addr, user["email"]))
    return {"ok": True}


@router.post("/logout")
async def logout(
    response: Response,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
    sparlio_session: Optional[str] = Cookie(None, alias=SESSION_COOKIE),
):
    """Revoke session token + clear httpOnly cookie."""
    from services.audit_log import audit_log

    token = extract_bearer(authorization, x_sparlio_token, sparlio_session)
    user = optional_user(
        authorization=authorization,
        x_sparlio_token=x_sparlio_token,
        sparlio_session=sparlio_session,
    )
    if token:
        revoke_session_token(token)
    _clear_session_cookie(response)
    if user:
        audit_log.record("logout", actor=user.get("email") or user.get("user_id") or "", outcome="ok")
    return {"ok": True}


@router.get("/me")
async def me(
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
    sparlio_session: Optional[str] = Cookie(None, alias=SESSION_COOKIE),
):
    user = require_user(
        authorization=authorization,
        x_sparlio_token=x_sparlio_token,
        sparlio_session=sparlio_session,
    )
    # Do not echo raw token in /me — cookie + client cache hold it
    public = {k: v for k, v in user.items() if k != "token"}
    try:
        from services.persona import is_creator_email

        public["is_creator"] = is_creator_email(public.get("email") or "")
    except Exception:
        public["is_creator"] = False
    return {"ok": True, "user": public}


def set_stripe_customer_id(email: str, customer_id: str) -> None:
    db_exec(
        "UPDATE users SET stripe_customer_id=? WHERE email=?",
        ((customer_id or "").strip(), email.strip().lower()),
    )

