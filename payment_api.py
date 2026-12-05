"""
Sparlio demo multi-method checkout (modular).
- Initializes checkout sessions
- Sends 6-digit verification via Brevo
- Logs demo_blocked orders to Supabase/Postgres (no raw card/IBAN storage)
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import secrets
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

import env_bootstrap  # noqa: F401
from auth_api import DATABASE_URL, get_conn, optional_user, send_email
from services.client_ip import client_ip
from services.rate_limit import public_write_limiter

logger = logging.getLogger("sparlio.payment_demo")

router = APIRouter(prefix="/api/checkout", tags=["checkout-demo"])

_OTP_TTL_SEC = 600
_DEMO_LOCK_MESSAGE = (
    "Demo-Modus: Der vollständige Zahlungs- und Verifizierungsablauf wurde erfolgreich "
    "durchlaufen. Echte Abbuchungen sind vom App-Inhaber für diese Version deaktiviert."
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_pg() -> bool:
    return (DATABASE_URL or "").startswith("postgres")


def _hash_code(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def _db_exec(query: str, params: tuple = (), fetch: str = "none"):
    is_pg = _is_pg()
    q = query.replace("?", "%s") if is_pg else query
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(q, params)
        res = None
        if fetch == "one":
            row = cur.fetchone()
            if row is not None:
                cols = [d[0] for d in cur.description]
                res = row if isinstance(row, dict) else dict(zip(cols, row))
        conn.commit()
        cur.close()
        return res
    finally:
        conn.close()


def ensure_demo_orders_table() -> None:
    """Local SQLite convenience; Supabase users create via SQL Editor."""
    if _is_pg():
        return
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL DEFAULT '',
                user_email_or_phone TEXT NOT NULL DEFAULT '',
                market_name TEXT NOT NULL DEFAULT '',
                items_json TEXT NOT NULL DEFAULT '[]',
                total_amount REAL NOT NULL DEFAULT 0,
                currency TEXT NOT NULL DEFAULT 'eur',
                payment_status TEXT NOT NULL DEFAULT 'pending',
                stripe_session_id TEXT,
                fulfillment TEXT NOT NULL DEFAULT 'abholung',
                delivery_address TEXT NOT NULL DEFAULT '',
                payment_method TEXT NOT NULL DEFAULT 'card',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
        cur.close()
    finally:
        conn.close()


def _parse_items_blob(raw: Any) -> tuple[List[Any], Dict[str, Any]]:
    """orders.items_json may be a list or {items, _checkout} envelope."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return [], {}
    if isinstance(raw, list):
        return raw, {}
    if isinstance(raw, dict):
        items = raw.get("items") if isinstance(raw.get("items"), list) else []
        chk = raw.get("_checkout") if isinstance(raw.get("_checkout"), dict) else {}
        # legacy demo envelope
        if not items and isinstance(raw.get("demo_meta"), dict):
            return [], {"meta": raw.get("demo_meta")}
        return items, chk
    return [], {}


def _order_by_checkout(checkout_id: str) -> Optional[Dict[str, Any]]:
    return _db_exec(
        "SELECT * FROM orders WHERE stripe_session_id = ?",
        (checkout_id,),
        fetch="one",
    )


def _save_order_blob(order_id: str, items: List[Any], checkout: Dict[str, Any], **extra) -> None:
    blob = json.dumps({"items": items, "_checkout": checkout}, ensure_ascii=False)
    sets = ["items_json = ?", "updated_at = ?"]
    params: List[Any] = [blob, _utc_now()]
    if "payment_status" in extra:
        sets.append("payment_status = ?")
        params.append(extra["payment_status"])
    if "payment_method" in extra:
        sets.append("payment_method = ?")
        params.append(extra["payment_method"])
    params.append(order_id)
    _db_exec(f"UPDATE orders SET {', '.join(sets)} WHERE order_id = ?", tuple(params))


class CheckoutItem(BaseModel):
    name: str
    price: float = 0
    quantity: int = 1


class CheckoutInitReq(BaseModel):
    items: List[CheckoutItem] = Field(default_factory=list)
    market_name: str = ""
    user_email: str = ""
    fulfillment: str = "abholung"
    delivery_address: str = ""
    delivery_fee: float = 0
    currency: str = "eur"
    payment_method: str = "card"  # card | google_pay | klarna | sepa | paypal


class CheckoutInitResp(BaseModel):
    ok: bool = True
    checkout_id: str
    order_id: str
    total_amount: float
    currency: str
    payment_method: str


class SendCodeReq(BaseModel):
    checkout_id: str
    payment_method: str = "card"
    card_brand: str = ""
    card_last4: str = ""
    cardholder_name: str = ""
    klarna_option: str = ""
    wallet_account: str = ""
    sepa_holder: str = ""
    paypal_account: str = ""


class AuthorizeReq(BaseModel):
    checkout_id: str
    code: str


def _validate_items(
    items: List[CheckoutItem], delivery_fee: float, fulfillment: str
) -> tuple[List[Dict[str, Any]], float]:
    if not items:
        raise HTTPException(400, "Warenkorb ist leer.")
    cleaned: List[Dict[str, Any]] = []
    sub = 0.0
    for raw in items:
        name = (raw.name or "").strip()
        if not name:
            continue
        qty = max(1, int(raw.quantity or 1))
        price = max(0.0, min(500.0, float(raw.price or 0) or 1.39))
        line = round(price * qty, 2)
        sub += line
        cleaned.append({"name": name, "price": round(price, 2), "quantity": qty, "line_total": line})
    if not cleaned:
        raise HTTPException(400, "Keine gültigen Artikel.")
    fee = max(0.0, float(delivery_fee or 0))
    if (fulfillment or "").lower() == "lieferung" and fee <= 0:
        fee = 3.90
    if (fulfillment or "").lower() != "lieferung":
        fee = 0.0
    return cleaned, round(sub + fee, 2)


def _mask_email(email: str) -> str:
    email = (email or "").strip()
    if "@" not in email:
        return ""
    local, _, domain = email.partition("@")
    if len(local) <= 2:
        return "***@" + domain
    return local[:2] + "***@" + domain


def _safe_meta(req: SendCodeReq, method: str) -> Dict[str, Any]:
    meta: Dict[str, Any] = {"payment_method": method}
    last4 = re.sub(r"\D", "", req.card_last4 or "")[-4:]
    if last4:
        meta["card_last4"] = last4
    if req.card_brand:
        meta["card_brand"] = req.card_brand[:32]
    if req.cardholder_name:
        meta["cardholder_name"] = req.cardholder_name.strip()[:80]
    if req.klarna_option:
        meta["klarna_option"] = req.klarna_option[:32]
    if req.wallet_account:
        wa = req.wallet_account.strip()
        if "@" in wa:
            local, _, domain = wa.partition("@")
            wa = (local[:2] + "***@" + domain) if local else "***"
        meta["wallet_account"] = wa[:80]
    if req.sepa_holder:
        meta["sepa_holder"] = req.sepa_holder.strip()[:80]
    if req.paypal_account:
        pa = req.paypal_account.strip()
        if "@" in pa:
            local, _, domain = pa.partition("@")
            pa = (local[:2] + "***@" + domain) if local else "***"
        meta["paypal_account"] = pa[:80]
    return meta


def _checkout_limit(request: Request, bucket: str) -> None:
    allowed, retry_after = public_write_limiter.allow(f"{bucket}:" + client_ip(request))
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many checkout attempts. Please wait.",
            headers={"Retry-After": str(retry_after)},
        )


@router.post("/init", response_model=CheckoutInitResp)
async def checkout_init(
    req: CheckoutInitReq,
    request: Request,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    _checkout_limit(request, "demo-checkout-init")
    ensure_demo_orders_table()
    items, total = _validate_items(req.items, req.delivery_fee, req.fulfillment)
    auth_user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    user_id = (auth_user or {}).get("user_id") or ""
    email = ((auth_user or {}).get("email") or req.user_email or "").strip().lower()
    if not user_id and email:
        user_id = email

    checkout_id = "chk_" + secrets.token_hex(8)
    order_id = "SP-" + uuid.uuid4().hex[:10].upper()
    method = (req.payment_method or "card").strip().lower()
    now = _utc_now()
    checkout_state = {
        "checkout_id": checkout_id,
        "code_hash": None,
        "exp": 0,
        "meta": {},
    }
    envelope = json.dumps({"items": items, "_checkout": checkout_state}, ensure_ascii=False)

    _db_exec(
        """
        INSERT INTO orders (
            order_id, user_id, user_email_or_phone, market_name, items_json, total_amount,
            currency, payment_status, stripe_session_id, fulfillment, delivery_address,
            payment_method, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending_demo', ?, ?, ?, ?, ?, ?)
        """,
        (
            order_id,
            user_id,
            email,
            (req.market_name or "").strip() or "Markt",
            envelope,
            total,
            (req.currency or "eur").lower(),
            checkout_id,
            (req.fulfillment or "abholung").lower(),
            (req.delivery_address or "").strip(),
            method,
            now,
            now,
        ),
    )

    return CheckoutInitResp(
        checkout_id=checkout_id,
        order_id=order_id,
        total_amount=total,
        currency=(req.currency or "eur").lower(),
        payment_method=method,
    )


@router.post("/send-code")
async def checkout_send_code(req: SendCodeReq, request: Request):
    _checkout_limit(request, "demo-checkout-code")
    ensure_demo_orders_table()
    checkout_id = (req.checkout_id or "").strip()
    row = _order_by_checkout(checkout_id)
    if not row:
        raise HTTPException(404, "Checkout-Sitzung nicht gefunden oder abgelaufen.")
    if (row.get("payment_status") or "") == "demo_blocked":
        raise HTTPException(400, "Diese Demo-Zahlung wurde bereits abgeschlossen.")

    items, chk = _parse_items_blob(row.get("items_json"))
    method = (req.payment_method or row.get("payment_method") or "card").strip().lower()
    meta = _safe_meta(req, method)
    code = f"{secrets.randbelow(900000) + 100000}"
    chk = {
        "checkout_id": checkout_id,
        "code_hash": _hash_code(code),
        "exp": time.time() + _OTP_TTL_SEC,
        "meta": meta,
    }
    _save_order_blob(row["order_id"], items, chk, payment_method=method)

    email = (row.get("user_email_or_phone") or "").strip()
    channel = "console"
    if email and "@" in email:
        try:
            channel = await send_email(
                email,
                f"sparlio. Sicherheitscode: {code}",
                (
                    f"<div style='font-family:system-ui,sans-serif;color:#163020'>"
                    f"<h2>Zahlungsbestätigung</h2>"
                    f"<p>Dein 6-stelliger Sicherheitscode (3D Secure / TAN):</p>"
                    f"<h1 style='letter-spacing:6px'>{code}</h1>"
                    f"<p>Gültig für 10 Minuten. Gib den Code in sparlio. ein, um fortzufahren.</p>"
                    f"<p style='font-size:12px;color:#64748b'>Keine Kartendaten wurden bei sparlio. gespeichert.</p>"
                    f"</div>"
                ),
                f"Dein sparlio. Sicherheitscode lautet: {code} (10 Min. gültig).",
            )
        except Exception as exc:
            logger.warning("Brevo verification send failed: %s", exc)
            channel = "console"

    if channel == "console":
        print(
            f"\n[SPARLIO CHECKOUT TAN -> {email or 'no-email'}] checkout={checkout_id} code={code}\n",
            flush=True,
        )

    return {
        "ok": True,
        "delivery": channel,
        "masked_email": _mask_email(email) if email else "",
        "dev_hint": code if channel == "console" else None,
    }


@router.post("/authorize")
async def checkout_authorize(req: AuthorizeReq, request: Request):
    _checkout_limit(request, "demo-checkout-auth")
    ensure_demo_orders_table()
    checkout_id = (req.checkout_id or "").strip()
    row = _order_by_checkout(checkout_id)
    if not row:
        raise HTTPException(404, "Checkout-Sitzung nicht gefunden oder abgelaufen.")

    items, chk = _parse_items_blob(row.get("items_json"))
    code_hash = chk.get("code_hash")
    exp = float(chk.get("exp") or 0)
    if not code_hash:
        raise HTTPException(400, "Bitte zuerst den Sicherheitscode anfordern.")
    if time.time() > exp:
        raise HTTPException(400, "Sicherheitscode abgelaufen. Bitte neu anfordern.")

    submitted = re.sub(r"\D", "", (req.code or "").strip())
    if len(submitted) != 6 or not hmac.compare_digest(str(code_hash), _hash_code(submitted)):
        raise HTTPException(400, "Ungültiger Sicherheitscode.")

    meta = chk.get("meta") if isinstance(chk.get("meta"), dict) else {}
    method = meta.get("payment_method") or row.get("payment_method") or "card"
    final_blob = json.dumps(
        {"items": items, "demo_meta": meta, "demo_lock": True},
        ensure_ascii=False,
    )
    _db_exec(
        """
        UPDATE orders
        SET payment_status = 'demo_blocked',
            payment_method = ?,
            items_json = ?,
            updated_at = ?
        WHERE order_id = ?
        """,
        (method, final_blob, _utc_now(), row["order_id"]),
    )

    return {
        "ok": True,
        "order_id": row["order_id"],
        "payment_status": "demo_blocked",
        "message": _DEMO_LOCK_MESSAGE,
    }
