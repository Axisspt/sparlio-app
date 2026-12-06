"""
Google + Apple OAuth for sparlio. accounts.

Security model (enterprise-style):
- CSRF state is HMAC-signed and time-limited
- Authorization codes are exchanged at the provider token endpoint
- ID tokens are verified with provider JWKS (iss/aud/exp/signature)
- User rows are upserted race-safely in Postgres (ON CONFLICT)
- Sessions use existing HMAC tokens + httpOnly cookie + audit trail
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

import env_bootstrap  # noqa: F401
from auth_api import (
    SESSION_COOKIE,
    _SESSION_SECRET,
    _is_pg,
    _set_session_cookie,
    db_exec,
    hash_password,
    issue_session_token,
    public_base_url,
)

router = APIRouter(prefix="/api/auth/oauth", tags=["auth-oauth"])

GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO = "https://www.googleapis.com/oauth2/v3/userinfo"
GOOGLE_JWKS = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")
APPLE_AUTH = "https://appleid.apple.com/auth/authorize"
APPLE_TOKEN = "https://appleid.apple.com/auth/token"
APPLE_JWKS = "https://appleid.apple.com/auth/keys"
APPLE_ISSUER = "https://appleid.apple.com"

_jwks_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_jwks_lock = threading.Lock()
_exchange_lock = threading.Lock()
# one-time codes: code -> {token, exp, email}
_oauth_exchanges: Dict[str, Dict[str, Any]] = {}


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64url_json(obj: Any) -> str:
    return _b64url(json.dumps(obj, separators=(",", ":")).encode("utf-8"))


def _sign_state(payload: Dict[str, Any]) -> str:
    raw = _b64url_json(payload)
    sig = hmac.new(_SESSION_SECRET.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def _parse_state(state: str) -> Optional[Dict[str, Any]]:
    try:
        raw, sig = state.rsplit(".", 1)
        expect = hmac.new(_SESSION_SECRET.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expect, sig):
            return None
        pad = "=" * (-len(raw) % 4)
        data = json.loads(base64.urlsafe_b64decode(raw + pad))
        if int(time.time()) > int(data.get("exp") or 0):
            return None
        return data
    except Exception:
        return None


def _google_configured() -> bool:
    return bool(
        (os.getenv("GOOGLE_CLIENT_ID") or "").strip()
        and (os.getenv("GOOGLE_CLIENT_SECRET") or "").strip()
    )


def _apple_configured() -> bool:
    return bool(
        (os.getenv("APPLE_CLIENT_ID") or "").strip()
        and (os.getenv("APPLE_TEAM_ID") or "").strip()
        and (os.getenv("APPLE_KEY_ID") or "").strip()
        and (os.getenv("APPLE_PRIVATE_KEY") or "").strip()
    )


def _callback_url(request: Request, provider: str) -> str:
    base = public_base_url(request)
    return f"{base}/api/auth/oauth/{provider}/callback"


def _frontend_done(
    request: Request,
    *,
    exchange: Optional[str] = None,
    error: Optional[str] = None,
) -> RedirectResponse:
    base = public_base_url(request)
    q: Dict[str, str] = {"tab": "konto", "auth": "oauth"}
    if exchange:
        q["oauth_code"] = exchange
    if error:
        q["oauth_error"] = error[:180]
    return RedirectResponse(f"{base}/?{urlencode(q)}", status_code=302)


def _audit(event: str, actor: str, outcome: str, meta: Optional[Dict[str, Any]] = None) -> None:
    try:
        from services.audit_log import audit_log

        audit_log.record(event, actor=actor or "", outcome=outcome, meta=meta or {})
    except Exception:
        pass


async def _fetch_jwks(url: str) -> Dict[str, Any]:
    now = time.time()
    with _jwks_lock:
        hit = _jwks_cache.get(url)
        if hit and hit[0] > now:
            return hit[1]
    async with httpx.AsyncClient(timeout=12.0) as client:
        r = await client.get(url)
        r.raise_for_status()
        data = r.json()
    with _jwks_lock:
        _jwks_cache[url] = (now + 3600, data)
    return data


def _verify_id_token(
    *,
    id_token: str,
    jwks: Dict[str, Any],
    audience: str,
    issuers: Tuple[str, ...],
) -> Dict[str, Any]:
    import jwt as pyjwt
    from jwt import PyJWK

    try:
        header = pyjwt.get_unverified_header(id_token)
    except Exception as exc:
        raise HTTPException(401, "Ungültiges ID-Token.") from exc
    kid = header.get("kid")
    alg = header.get("alg") or "RS256"
    if alg not in ("RS256", "ES256"):
        raise HTTPException(401, "Ungültiger Token-Algorithmus.")
    keys: List[Dict[str, Any]] = list(jwks.get("keys") or [])
    jwk = next((k for k in keys if k.get("kid") == kid), None)
    if not jwk:
        raise HTTPException(401, "OAuth-Schlüssel nicht gefunden.")
    try:
        public_key = PyJWK.from_dict(jwk).key
        claims = pyjwt.decode(
            id_token,
            key=public_key,
            algorithms=[alg],
            audience=audience,
            options={"require": ["exp", "iat", "sub"]},
        )
    except Exception as exc:
        raise HTTPException(401, "ID-Token-Prüfung fehlgeschlagen.") from exc
    iss = str(claims.get("iss") or "")
    if iss not in issuers:
        raise HTTPException(401, "Ungültiger Token-Aussteller.")
    return claims


def _ensure_oauth_columns() -> None:
    from auth_api import _ensure_column, get_conn

    conn = get_conn()
    cur = conn.cursor()
    _ensure_column(cur, "users", "google_sub", "TEXT")
    _ensure_column(cur, "users", "apple_sub", "TEXT")
    _ensure_column(cur, "users", "auth_providers", "TEXT")
    # Unique provider subject indexes (best-effort)
    try:
        if _is_pg():
            cur.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS users_google_sub_uidx ON users (google_sub) WHERE google_sub IS NOT NULL AND google_sub <> ''"
            )
            cur.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS users_apple_sub_uidx ON users (apple_sub) WHERE apple_sub IS NOT NULL AND apple_sub <> ''"
            )
    except Exception:
        pass
    conn.commit()
    cur.close()
    conn.close()


def _upsert_oauth_user(
    *,
    email: str,
    name: str,
    provider: str,
    sub: str,
) -> Dict[str, Any]:
    """Race-safe provision: existing email/sub → update; else insert."""
    _ensure_oauth_columns()
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        raise HTTPException(400, "OAuth-Konto ohne E-Mail — bitte E-Mail-Freigabe erlauben.")
    name = (name or email.split("@")[0]).strip()[:120]
    sub = (sub or "").strip()
    if not sub:
        raise HTTPException(400, "OAuth-Konto ohne stabile ID.")
    user_id = "usr_" + uuid.uuid5(uuid.NAMESPACE_URL, f"sparlio:{email}").hex[:16]
    col = "google_sub" if provider == "google" else "apple_sub"

    existing = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if not existing and sub:
        existing = db_exec(f"SELECT * FROM users WHERE {col} = ?", (sub,), fetch="one")

    providers = set()
    if existing:
        raw = (existing.get("auth_providers") or "").strip()
        if raw:
            providers.update(p for p in raw.split(",") if p)
        # Prevent provider-sub collision onto a different email
        other = db_exec(
            f"SELECT email FROM users WHERE {col} = ? AND email <> ?",
            (sub, existing["email"]),
            fetch="one",
        )
        if other:
            raise HTTPException(409, "Dieses Social-Konto ist bereits mit einem anderen Benutzer verknüpft.")
    providers.add(provider)
    providers.add("email")
    prov_str = ",".join(sorted(providers))

    if existing:
        db_exec(
            f"UPDATE users SET name=?, verified=1, user_id=COALESCE(NULLIF(user_id,''), ?), {col}=?, auth_providers=? WHERE email=?",
            (
                name or existing.get("name") or email.split("@")[0],
                user_id,
                sub,
                prov_str,
                existing["email"],
            ),
        )
        email = existing["email"]
    else:
        ph = hash_password(secrets.token_urlsafe(32))
        if _is_pg():
            # Atomic insert; conflict on email → update link fields
            db_exec(
                f"""
                INSERT INTO users (email, name, pass_hash, verified, address, otp_code, otp_expires, otp_purpose, user_id, {col}, auth_providers)
                VALUES (?, ?, ?, 1, '', '', 0, '', ?, ?, ?)
                ON CONFLICT (email) DO UPDATE SET
                  verified = 1,
                  {col} = EXCLUDED.{col},
                  auth_providers = EXCLUDED.auth_providers,
                  name = COALESCE(NULLIF(users.name,''), EXCLUDED.name),
                  user_id = COALESCE(NULLIF(users.user_id,''), EXCLUDED.user_id)
                """,
                (email, name, ph, user_id, sub, prov_str),
            )
        else:
            try:
                db_exec(
                    f"INSERT INTO users (email, name, pass_hash, verified, address, otp_code, otp_expires, otp_purpose, user_id, {col}, auth_providers) "
                    f"VALUES (?, ?, ?, 1, '', '', 0, '', ?, ?, ?)",
                    (email, name, ph, user_id, sub, prov_str),
                )
            except Exception:
                db_exec(
                    f"UPDATE users SET verified=1, {col}=?, auth_providers=?, user_id=COALESCE(NULLIF(user_id,''), ?) WHERE email=?",
                    (sub, prov_str, user_id, email),
                )

    row = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if not row:
        raise HTTPException(500, "Konto konnte nicht angelegt werden.")
    uid = (row.get("user_id") or "").strip() or user_id
    if not (row.get("user_id") or "").strip():
        db_exec("UPDATE users SET user_id=? WHERE email=?", (uid, email))
        row["user_id"] = uid
    return row


def _mint_exchange(token: str, email: str) -> str:
    code = secrets.token_urlsafe(24)
    with _exchange_lock:
        # prune
        now = time.time()
        dead = [k for k, v in _oauth_exchanges.items() if float(v.get("exp") or 0) < now]
        for k in dead:
            _oauth_exchanges.pop(k, None)
        _oauth_exchanges[code] = {"token": token, "email": email, "exp": now + 120}
    return code


def _consume_exchange(code: str) -> Optional[Dict[str, Any]]:
    with _exchange_lock:
        item = _oauth_exchanges.pop((code or "").strip(), None)
    if not item:
        return None
    if time.time() > float(item.get("exp") or 0):
        return None
    return item


def _finish_login(request: Request, row: Dict[str, Any], provider: str) -> RedirectResponse:
    uid = (row.get("user_id") or "").strip()
    email = row["email"]
    token = issue_session_token(user_id=uid, email=email)
    exchange = _mint_exchange(token, email)
    out = _frontend_done(request, exchange=exchange)
    _set_session_cookie(out, token)
    _audit("oauth_login", email, "ok", {"provider": provider, "user_id": uid})
    return out


@router.get("/google/start")
async def google_start(request: Request):
    if not _google_configured():
        return _frontend_done(
            request,
            error="Google Login ist noch nicht eingerichtet (GOOGLE_CLIENT_ID / SECRET fehlen).",
        )
    state = _sign_state(
        {
            "p": "google",
            "n": secrets.token_urlsafe(12),
            "exp": int(time.time()) + 600,
        }
    )
    params = {
        "client_id": os.getenv("GOOGLE_CLIENT_ID", "").strip(),
        "redirect_uri": _callback_url(request, "google"),
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "online",
        "include_granted_scopes": "true",
        "prompt": "select_account",
        "state": state,
    }
    return RedirectResponse(f"{GOOGLE_AUTH}?{urlencode(params)}", status_code=302)


@router.get("/google/callback")
async def google_callback(request: Request, response: Response):
    if not _google_configured():
        return _frontend_done(request, error="Google Login nicht konfiguriert.")
    q = request.query_params
    if q.get("error"):
        _audit("oauth_login", "", "fail", {"provider": "google", "error": q.get("error")})
        return _frontend_done(request, error=q.get("error_description") or q.get("error") or "Google abgebrochen")
    code = (q.get("code") or "").strip()
    state = (q.get("state") or "").strip()
    st = _parse_state(state)
    if not code or not st or st.get("p") != "google":
        _audit("oauth_login", "", "fail", {"provider": "google", "error": "bad_state"})
        return _frontend_done(request, error="Ungültiger Google-Login.")

    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    redirect_uri = _callback_url(request, "google")
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            tok = await client.post(
                GOOGLE_TOKEN,
                data={
                    "code": code,
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            tok.raise_for_status()
            body = tok.json() or {}
            access = body.get("access_token")
            id_token = (body.get("id_token") or "").strip()
            if not access and not id_token:
                return _frontend_done(request, error="Google Token fehlgeschlagen.")

            claims: Dict[str, Any] = {}
            if id_token:
                jwks = await _fetch_jwks(GOOGLE_JWKS)
                claims = _verify_id_token(
                    id_token=id_token,
                    jwks=jwks,
                    audience=client_id,
                    issuers=GOOGLE_ISSUERS,
                )

            info: Dict[str, Any] = {}
            if access:
                ui = await client.get(
                    GOOGLE_USERINFO,
                    headers={"Authorization": f"Bearer {access}"},
                )
                ui.raise_for_status()
                info = ui.json() or {}

            # Prefer verified ID-token claims; fall back to userinfo
            email = (claims.get("email") or info.get("email") or "").strip().lower()
            email_verified = claims.get("email_verified", info.get("email_verified"))
            if email_verified is False:
                return _frontend_done(request, error="Google-E-Mail ist nicht verifiziert.")
            name = (
                claims.get("name")
                or info.get("name")
                or claims.get("given_name")
                or info.get("given_name")
                or (email.split("@")[0] if email else "Google Nutzer")
            )
            sub = str(claims.get("sub") or info.get("sub") or "").strip()
            if not sub:
                return _frontend_done(request, error="Google-Konto ohne ID.")
    except HTTPException as e:
        _audit("oauth_login", "", "fail", {"provider": "google", "error": str(e.detail)})
        return _frontend_done(request, error=str(e.detail))
    except Exception:
        _audit("oauth_login", "", "fail", {"provider": "google", "error": "exchange"})
        return _frontend_done(request, error="Google Anmeldung fehlgeschlagen.")

    try:
        row = _upsert_oauth_user(email=email, name=str(name).strip(), provider="google", sub=sub)
    except HTTPException as e:
        _audit("oauth_login", email, "fail", {"provider": "google", "error": str(e.detail)})
        return _frontend_done(request, error=str(e.detail))
    return _finish_login(request, row, "google")


def _apple_client_secret() -> str:
    """Build ES256 client secret JWT for Apple token exchange."""
    try:
        import jwt as pyjwt
    except Exception as exc:  # pragma: no cover
        raise RuntimeError("PyJWT required for Apple Sign In (pip install PyJWT cryptography)") from exc

    team_id = os.getenv("APPLE_TEAM_ID", "").strip()
    client_id = os.getenv("APPLE_CLIENT_ID", "").strip()
    key_id = os.getenv("APPLE_KEY_ID", "").strip()
    private_key = (os.getenv("APPLE_PRIVATE_KEY") or "").strip().replace("\\n", "\n")
    now = int(time.time())
    headers = {"kid": key_id, "alg": "ES256"}
    payload = {
        "iss": team_id,
        "iat": now,
        "exp": now + 1800,
        "aud": "https://appleid.apple.com",
        "sub": client_id,
    }
    return pyjwt.encode(payload, private_key, algorithm="ES256", headers=headers)


@router.get("/apple/start")
async def apple_start(request: Request):
    if not _apple_configured():
        return _frontend_done(
            request,
            error="Apple Login ist noch nicht eingerichtet (APPLE_CLIENT_ID / TEAM / KEY fehlen).",
        )
    state = _sign_state(
        {
            "p": "apple",
            "n": secrets.token_urlsafe(12),
            "exp": int(time.time()) + 600,
        }
    )
    params = {
        "client_id": os.getenv("APPLE_CLIENT_ID", "").strip(),
        "redirect_uri": _callback_url(request, "apple"),
        "response_type": "code id_token",
        "response_mode": "form_post",
        "scope": "name email",
        "state": state,
    }
    return RedirectResponse(f"{APPLE_AUTH}?{urlencode(params)}", status_code=302)


@router.post("/apple/callback")
async def apple_callback_post(request: Request):
    return await _apple_callback(request)


@router.get("/apple/callback")
async def apple_callback_get(request: Request):
    return await _apple_callback(request)


async def _apple_callback(request: Request):
    if not _apple_configured():
        return _frontend_done(request, error="Apple Login nicht konfiguriert.")

    form: Dict[str, str] = {}
    if request.method == "POST":
        try:
            data = await request.form()
            form = {k: str(v) for k, v in data.items()}
        except Exception:
            form = {}
    else:
        form = {k: str(v) for k, v in request.query_params.items()}

    if form.get("error"):
        _audit("oauth_login", "", "fail", {"provider": "apple", "error": form.get("error")})
        return _frontend_done(request, error=form.get("error_description") or form.get("error") or "Apple abgebrochen")

    state = (form.get("state") or "").strip()
    st = _parse_state(state)
    if not st or st.get("p") != "apple":
        _audit("oauth_login", "", "fail", {"provider": "apple", "error": "bad_state"})
        return _frontend_done(request, error="Ungültiger Apple-Login.")

    id_token = (form.get("id_token") or "").strip()
    code = (form.get("code") or "").strip()
    user_json = (form.get("user") or "").strip()
    client_id = os.getenv("APPLE_CLIENT_ID", "").strip()

    if code:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                tok = await client.post(
                    APPLE_TOKEN,
                    data={
                        "client_id": client_id,
                        "client_secret": _apple_client_secret(),
                        "code": code,
                        "grant_type": "authorization_code",
                        "redirect_uri": _callback_url(request, "apple"),
                    },
                )
                tok.raise_for_status()
                id_token = (tok.json() or {}).get("id_token") or id_token
        except Exception:
            _audit("oauth_login", "", "fail", {"provider": "apple", "error": "token_exchange"})
            # Continue if form already included id_token

    if not id_token:
        return _frontend_done(request, error="Apple Token fehlgeschlagen.")

    try:
        jwks = await _fetch_jwks(APPLE_JWKS)
        claims = _verify_id_token(
            id_token=id_token,
            jwks=jwks,
            audience=client_id,
            issuers=(APPLE_ISSUER,),
        )
    except HTTPException as e:
        _audit("oauth_login", "", "fail", {"provider": "apple", "error": str(e.detail)})
        return _frontend_done(request, error=str(e.detail))
    except Exception:
        _audit("oauth_login", "", "fail", {"provider": "apple", "error": "jwks"})
        return _frontend_done(request, error="Apple Token-Prüfung fehlgeschlagen.")

    email = (claims.get("email") or "").strip().lower()
    sub = str(claims.get("sub") or "").strip()
    name = ""
    if user_json:
        try:
            u = json.loads(user_json)
            name = " ".join(
                filter(
                    None,
                    [
                        (u.get("name") or {}).get("firstName"),
                        (u.get("name") or {}).get("lastName"),
                    ],
                )
            ).strip()
        except Exception:
            name = ""
    if not name:
        name = email.split("@")[0] if email else "Apple Nutzer"
    if not email and sub:
        _ensure_oauth_columns()
        existing = db_exec("SELECT * FROM users WHERE apple_sub = ?", (sub,), fetch="one")
        if existing:
            email = existing["email"]
            name = existing.get("name") or name
    if not email:
        return _frontend_done(request, error="Apple hat keine E-Mail geliefert.")
    if not sub:
        return _frontend_done(request, error="Apple-Konto ohne ID.")

    try:
        row = _upsert_oauth_user(email=email, name=name, provider="apple", sub=sub)
    except HTTPException as e:
        _audit("oauth_login", email, "fail", {"provider": "apple", "error": str(e.detail)})
        return _frontend_done(request, error=str(e.detail))
    return _finish_login(request, row, "apple")


@router.post("/exchange")
async def oauth_exchange(request: Request, response: Response):
    """Swap one-time oauth_code for session user (avoids long-lived token in URL)."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    code = str((body or {}).get("code") or "").strip()
    item = _consume_exchange(code)
    if not item:
        raise HTTPException(400, "OAuth-Code ungültig oder abgelaufen.")
    token = item["token"]
    _set_session_cookie(response, token)
    from auth_api import require_user

    user = require_user(authorization=f"Bearer {token}", x_sparlio_token=token, sparlio_session=None)
    public = {k: v for k, v in user.items() if k != "token"}
    try:
        from services.persona import is_creator_email

        public["is_creator"] = is_creator_email(public.get("email") or "")
    except Exception:
        public["is_creator"] = False
    public["token"] = token
    return {"ok": True, "user": public}


@router.get("/status")
async def oauth_status():
    return {
        "ok": True,
        "google": _google_configured(),
        "apple": _apple_configured(),
        "live": {
            "google": _google_configured(),
            "apple": _apple_configured(),
            "note": "Provider keys must be set in env for real redirects to Google/Apple.",
        },
    }
