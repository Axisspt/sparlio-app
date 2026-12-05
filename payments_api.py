"""
Sparlio Stripe Checkout + Supabase (Postgres via DATABASE_URL) orders + Brevo receipts.
Never stores raw card numbers — only Stripe session IDs and order metadata.
"""
from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

import env_bootstrap  # noqa: F401
# Reuse existing Sparlio helpers (Supabase/Postgres + Brevo/Resend email + auth).
from auth_api import (
    DATABASE_URL,
    get_conn,
    optional_user,
    public_base_url,
    require_user,
    send_email,
    set_stripe_customer_id,
)

logger = logging.getLogger("sparlio.payments")

router = APIRouter(prefix="/api", tags=["payments"])


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_pg() -> bool:
    return (DATABASE_URL or "").startswith("postgres")


def _orders_exec(query: str, params: tuple = (), fetch: str = "none") -> Optional[Dict[str, Any]]:
    """Run SQL against Supabase Postgres (DATABASE_URL) using the shared auth DB helper."""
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
                if isinstance(row, dict):
                    res = row
                else:
                    res = dict(zip(cols, row))
        elif fetch == "all":
            rows = cur.fetchall()
            cols = [d[0] for d in cur.description] if cur.description else []
            res = []
            for row in rows:
                if isinstance(row, dict):
                    res.append(row)
                else:
                    res.append(dict(zip(cols, row)))
        conn.commit()
        cur.close()
        return res
    finally:
        conn.close()


def ensure_orders_table_local() -> None:
    """
    Local-only convenience when DATABASE_URL is not Postgres.
    Supabase users should create the table via the SQL Editor (see project docs / agent reply).
    """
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


def _stripe_secret() -> str:
    return (os.getenv("STRIPE_SECRET_KEY") or "").strip()


def _stripe_publishable() -> str:
    return (os.getenv("STRIPE_PUBLISHABLE_KEY") or "").strip()


def _stripe_webhook_secret() -> str:
    return (os.getenv("STRIPE_WEBHOOK_SECRET") or "").strip()


def stripe_configured() -> bool:
    key = _stripe_secret()
    if not key:
        return False
    # Placeholder / empty sandbox marker
    if "placeholder" in key.lower() or key.endswith("_here"):
        return False
    return key.startswith("sk_test_") or key.startswith("sk_live_")


def _public_base_url(request: Request) -> str:
    return public_base_url(request)


def _get_or_create_stripe_customer(*, email: str, user_id: str, existing_id: str = "") -> Optional[str]:
    """Vault payment methods on a Stripe Customer — never store raw card data."""
    if not email or "@" not in email or not stripe_configured():
        return None
    try:
        import stripe  # type: ignore
    except ImportError:
        return None
    stripe.api_key = _stripe_secret()
    cid = (existing_id or "").strip()
    if cid:
        try:
            stripe.Customer.retrieve(cid)
            return cid
        except Exception:
            cid = ""
    try:
        customer = stripe.Customer.create(
            email=email,
            metadata={"sparlio_user_id": user_id or "", "sparlio_email": email},
        )
        cid = customer.id
        if email:
            set_stripe_customer_id(email, cid)
        return cid
    except Exception as exc:
        logger.warning("Stripe Customer create failed: %s", exc)
        return None


class CartItem(BaseModel):
    name: str
    price: float = 0
    quantity: int = 1


class CheckoutRequest(BaseModel):
    items: List[CartItem] = Field(default_factory=list)
    market_name: str = ""
    user_id: str = ""
    user_email_or_phone: str = ""
    fulfillment: str = "abholung"  # abholung | lieferung
    delivery_address: str = ""
    payment_method: str = "card"  # card | klarna | sepa | ideal
    delivery_fee: float = 0
    currency: str = "eur"


def _validate_and_total(req: CheckoutRequest) -> tuple[List[Dict[str, Any]], float]:
    if not req.items:
        raise HTTPException(status_code=400, detail="Cart is empty")
    cleaned: List[Dict[str, Any]] = []
    subtotal = 0.0
    for raw in req.items:
        name = (raw.name or "").strip()
        if not name:
            continue
        qty = max(1, int(raw.quantity or 1))
        price = max(0.0, float(raw.price or 0))
        # Server-side sanity clamp (demo catalog prices)
        if price <= 0:
            price = 1.39
        if price > 500:
            price = 500.0
        line = round(price * qty, 2)
        subtotal += line
        cleaned.append({"name": name, "price": round(price, 2), "quantity": qty, "line_total": line})
    if not cleaned:
        raise HTTPException(status_code=400, detail="No valid cart items")
    fee = max(0.0, float(req.delivery_fee or 0))
    if (req.fulfillment or "").lower() == "lieferung" and fee <= 0:
        fee = 3.90
    if (req.fulfillment or "").lower() != "lieferung":
        fee = 0.0
    total = round(subtotal + fee, 2)
    if total <= 0:
        raise HTTPException(status_code=400, detail="Invalid total")
    return cleaned, total


def _insert_pending_order(
    *,
    order_id: str,
    req: CheckoutRequest,
    items: List[Dict[str, Any]],
    total: float,
    stripe_session_id: Optional[str] = None,
    owner_user_id: str = "",
    owner_email: str = "",
) -> None:
    ensure_orders_table_local()
    now = _utc_now()
    user_id = (owner_user_id or req.user_id or "").strip() or (owner_email or req.user_email_or_phone or "").strip()
    contact = (owner_email or req.user_email_or_phone or "").strip()
    _orders_exec(
        """
        INSERT INTO orders (
            order_id, user_id, user_email_or_phone, market_name, items_json, total_amount,
            currency, payment_status, stripe_session_id, fulfillment, delivery_address,
            payment_method, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?)
        """,
        (
            order_id,
            user_id,
            contact,
            (req.market_name or "").strip() or "Markt",
            json.dumps(items, ensure_ascii=False),
            total,
            (req.currency or "eur").lower(),
            stripe_session_id,
            (req.fulfillment or "abholung").lower(),
            (req.delivery_address or "").strip(),
            (req.payment_method or "card").lower(),
            now,
            now,
        ),
        fetch="none",
    )


def _mark_order_paid(order_id: str, stripe_session_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Mark paid. Returns (order_dict, newly_paid: bool). newly_paid is False if already paid."""
    from services.payment_status import can_transition

    ensure_orders_table_local()
    row = _orders_exec(
        "SELECT * FROM orders WHERE order_id = ?",
        (order_id,),
        fetch="one",
    )
    if not row:
        return None
    already_paid = (row.get("payment_status") or "").lower() == "paid"
    # Avoid overwriting an existing session id with NULL
    sid = stripe_session_id or row.get("stripe_session_id")
    if not already_paid:
        cur_status = (row.get("payment_status") or "pending").lower()
        if not can_transition(cur_status, "paid"):
            logger.warning("blocked status transition %s → paid for %s", cur_status, order_id)
            return row
        _orders_exec(
            """
            UPDATE orders
            SET payment_status = 'paid',
                stripe_session_id = ?,
                updated_at = ?
            WHERE order_id = ?
            """,
            (sid, _utc_now(), order_id),
            fetch="none",
        )
    elif stripe_session_id:
        _orders_exec(
            """
            UPDATE orders
            SET stripe_session_id = COALESCE(stripe_session_id, ?),
                updated_at = ?
            WHERE order_id = ?
            """,
            (stripe_session_id, _utc_now(), order_id),
            fetch="none",
        )
    updated = _orders_exec("SELECT * FROM orders WHERE order_id = ?", (order_id,), fetch="one")
    if updated is not None:
        updated["_newly_paid"] = not already_paid
    return updated


async def _send_order_confirmation_email(order: Dict[str, Any]) -> str:
    """Send order receipt via existing Brevo/Resend helper (auth_api.send_email)."""
    contact = (order.get("user_email_or_phone") or "").strip()
    if "@" not in contact:
        logger.info("No email on order %s — skipping Brevo receipt", order.get("order_id"))
        return "skipped"
    try:
        items = order.get("items_json") or "[]"
        if isinstance(items, str):
            parsed = json.loads(items)
        else:
            parsed = items
    except Exception:
        parsed = []
    lines = []
    for it in parsed[:40]:
        if isinstance(it, dict):
            lines.append(f"- {it.get('name', '?')} × {it.get('quantity', 1)} — {float(it.get('price') or 0):.2f} €")
        else:
            lines.append(f"- {it}")
    total = float(order.get("total_amount") or 0)
    currency = (order.get("currency") or "eur").upper()
    oid = order.get("order_id") or ""
    market = order.get("market_name") or ""
    fulfillment = order.get("fulfillment") or "abholung"
    subject = f"sparlio. Bestellbestätigung {oid}"
    text_body = (
        f"Danke für deine Bestellung bei sparlio.!\n\n"
        f"Bestellnr.: {oid}\nMarkt: {market}\nArt: {fulfillment}\n"
        f"Summe: {total:.2f} {currency}\nStatus: bezahlt\n\n"
        f"Artikel:\n" + ("\n".join(lines) if lines else "-") + "\n\n"
        f"Keine Kartendaten wurden bei sparlio. gespeichert."
    )
    html_body = f"""
    <div style="font-family:system-ui,sans-serif;max-width:560px;margin:0 auto;color:#163020">
      <h2 style="margin:0 0 8px">Bestellung bestätigt ✅</h2>
      <p style="margin:0 0 12px;color:#475569">Danke für deine Bestellung bei <strong>sparlio.</strong></p>
      <p><strong>Bestellnr.:</strong> {oid}<br/>
         <strong>Markt:</strong> {market}<br/>
         <strong>Art:</strong> {fulfillment}<br/>
         <strong>Summe:</strong> {total:.2f} {currency}</p>
      <pre style="background:#f7f7f2;padding:12px;border-radius:12px;white-space:pre-wrap">{chr(10).join(lines) or '-'}</pre>
      <p style="font-size:12px;color:#64748b">Zahlung sicher verarbeitet. Keine Kartendaten bei sparlio. gespeichert.</p>
    </div>
    """
    try:
        channel = await send_email(contact, subject, html_body, text_body)
        logger.info("Order %s confirmation emailed via %s", oid, channel)
        return channel
    except Exception as exc:
        logger.warning("Brevo/email confirmation failed for %s: %s", oid, exc)
        return "error"


def _payment_method_types(method: str) -> List[str]:
    m = (method or "card").lower()
    if m == "klarna":
        return ["klarna", "card"]
    if m in ("sepa", "sepa_debit"):
        # Bestellen UI groups SEPA + iDEAL
        return ["sepa_debit", "ideal", "card"]
    if m == "ideal":
        return ["ideal", "sepa_debit", "card"]
    # Card checkout still offers common EU alternatives in Stripe Checkout
    return ["card", "sepa_debit", "ideal", "klarna"]


def _create_stripe_checkout_session(
    *,
    request: Request,
    order_id: str,
    req: CheckoutRequest,
    items: List[Dict[str, Any]],
    total: float,
    owner_user_id: str = "",
    owner_email: str = "",
    stripe_customer_id: str = "",
) -> Dict[str, Any]:
    try:
        import stripe  # type: ignore
    except ImportError as exc:
        raise HTTPException(
            status_code=500,
            detail="stripe package missing — run: pip install stripe",
        ) from exc

    stripe.api_key = _stripe_secret()
    base = _public_base_url(request)
    line_items = []
    for it in items:
        line_items.append(
            {
                "quantity": it["quantity"],
                "price_data": {
                    "currency": (req.currency or "eur").lower(),
                    "unit_amount": int(round(float(it["price"]) * 100)),
                    "product_data": {"name": it["name"][:120]},
                },
            }
        )
    fee = max(0.0, float(req.delivery_fee or 0))
    if (req.fulfillment or "").lower() == "lieferung":
        if fee <= 0:
            fee = 3.90
        line_items.append(
            {
                "quantity": 1,
                "price_data": {
                    "currency": (req.currency or "eur").lower(),
                    "unit_amount": int(round(fee * 100)),
                    "product_data": {"name": "Lieferung / Delivery"},
                },
            }
        )

    success_url = f"{base}/api/payment-success?order_id={order_id}&session_id={{CHECKOUT_SESSION_ID}}"
    cancel_url = f"{base}/?payment=cancel&order_id={order_id}"

    email = (owner_email or req.user_email_or_phone or "").strip()
    uid = (owner_user_id or req.user_id or "").strip()
    customer_id = _get_or_create_stripe_customer(
        email=email if "@" in email else "",
        user_id=uid,
        existing_id=stripe_customer_id,
    )

    params: Dict[str, Any] = {
        "mode": "payment",
        "line_items": line_items,
        "success_url": success_url,
        "cancel_url": cancel_url,
        "client_reference_id": order_id,
        "metadata": {
            "order_id": order_id,
            "user_id": uid[:120],
            "market_name": (req.market_name or "")[:120],
            "fulfillment": (req.fulfillment or "")[:40],
        },
        "payment_method_types": _payment_method_types(req.payment_method),
    }
    # Attach Stripe Customer for one-tap / saved methods on future checkouts.
    # setup_future_usage vaults reusable methods (card / SEPA) — not Klarna.
    pm = (req.payment_method or "card").lower()
    if customer_id:
        params["customer"] = customer_id
        if pm in ("card", "sepa", "sepa_debit", ""):
            params["payment_intent_data"] = {"setup_future_usage": "off_session"}
    elif "@" in email:
        params["customer_email"] = email
        params["customer_creation"] = "always"
        if pm in ("card", "sepa", "sepa_debit", ""):
            params["payment_intent_data"] = {"setup_future_usage": "off_session"}

    session = stripe.checkout.Session.create(**params)
    # Persist newly created customer id from Checkout when we used customer_creation
    try:
        created_cus = getattr(session, "customer", None) or (session.get("customer") if isinstance(session, dict) else None)
        if created_cus and email and "@" in email and not customer_id:
            set_stripe_customer_id(email, str(created_cus))
            customer_id = str(created_cus)
    except Exception:
        pass
    return {"id": session.id, "url": session.url, "customer_id": customer_id or ""}


@router.get("/payments/config")
def payments_config():
    configured = stripe_configured()
    return {
        "stripe_configured": configured,
        "mode": "stripe" if configured else "local",
        "publishable_key": _stripe_publishable() if configured else "",
        "supported_methods": ["card", "klarna", "sepa", "ideal"],
    }


@router.post("/create-checkout-session")
async def create_checkout_session(
    req: CheckoutRequest,
    request: Request,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
    x_idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    from services.audit_log import audit_log
    from services.client_ip import client_ip
    from services.edge_metrics import metrics
    from services.idempotency import get_cached, put_cached
    from services.rate_limit import public_write_limiter
    from services.stripe_webhooks import sandbox_pay_allowed

    allowed, retry_after = public_write_limiter.allow("checkout:" + client_ip(request))
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many checkout attempts. Please wait.",
            headers={"Retry-After": str(retry_after)},
        )

    idem_key = (x_idempotency_key or request.headers.get("x-idempotency-key") or "").strip()
    if idem_key:
        cached = get_cached(get_conn, idem_key, "create-checkout-session")
        if cached:
            metrics.incr("checkout_idempotent_hit")
            return cached

    items, total = _validate_and_total(req)
    order_id = "SP-" + uuid.uuid4().hex[:10].upper()
    base = _public_base_url(request)
    auth_user = optional_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    owner_user_id = (auth_user or {}).get("user_id") or ""
    owner_email = (auth_user or {}).get("email") or ""
    stripe_cus = (auth_user or {}).get("stripe_customer_id") or ""
    # Prefer authenticated identity over client-supplied fields
    if not owner_email and "@" in (req.user_email_or_phone or ""):
        owner_email = req.user_email_or_phone.strip()
    if not owner_user_id:
        owner_user_id = (req.user_id or "").strip() or owner_email

    if stripe_configured():
        try:
            session = _create_stripe_checkout_session(
                request=request,
                order_id=order_id,
                req=req,
                items=items,
                total=total,
                owner_user_id=owner_user_id,
                owner_email=owner_email,
                stripe_customer_id=stripe_cus,
            )
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Stripe session create failed")
            raise HTTPException(status_code=502, detail=f"Stripe error: {exc}") from exc
        _insert_pending_order(
            order_id=order_id,
            req=req,
            items=items,
            total=total,
            stripe_session_id=session["id"],
            owner_user_id=owner_user_id,
            owner_email=owner_email,
        )
        out = {
            "ok": True,
            "mode": "stripe",
            "order_id": order_id,
            "total_amount": total,
            "currency": (req.currency or "eur").lower(),
            "checkout_url": session["url"],
            "session_id": session["id"],
            "publishable_key": _stripe_publishable(),
        }
        metrics.incr("checkout_created")
        audit_log.record("checkout_create", actor=owner_email or owner_user_id, outcome="stripe", meta={"order_id": order_id})
        if idem_key:
            put_cached(get_conn, idem_key, "create-checkout-session", out)
        return out

    if not sandbox_pay_allowed():
        raise HTTPException(
            status_code=503,
            detail="Stripe is not configured and sandbox checkout is disabled on this host.",
        )

    # Safe sandbox fallback — no Stripe keys required for local E2E testing.
    _insert_pending_order(
        order_id=order_id,
        req=req,
        items=items,
        total=total,
        stripe_session_id=f"sandbox_{order_id}",
        owner_user_id=owner_user_id,
        owner_email=owner_email,
    )
    checkout_url = f"{base}/api/payment-success?order_id={order_id}&sandbox=1"
    out = {
        "ok": True,
        "mode": "sandbox",
        "order_id": order_id,
        "total_amount": total,
        "currency": (req.currency or "eur").lower(),
        "checkout_url": checkout_url,
        "session_id": f"sandbox_{order_id}",
    }
    metrics.incr("checkout_created")
    audit_log.record("checkout_create", actor=owner_email or owner_user_id, outcome="sandbox", meta={"order_id": order_id})
    if idem_key:
        put_cached(get_conn, idem_key, "create-checkout-session", out)
    return out


@router.get("/payment-success")
async def payment_success(
    order_id: str = Query(...),
    session_id: Optional[str] = Query(None),
    sandbox: Optional[str] = Query(None),
):
    from services.audit_log import audit_log
    from services.edge_metrics import metrics
    from services.stripe_webhooks import sandbox_pay_allowed

    order_id = (order_id or "").strip()
    if not order_id:
        raise HTTPException(status_code=400, detail="Missing order_id")

    if sandbox and not sandbox_pay_allowed():
        raise HTTPException(status_code=403, detail="Sandbox payment completion disabled.")

    # Optional Stripe session verification when keys are present
    verified_session = None
    if session_id and stripe_configured() and not sandbox:
        try:
            import stripe  # type: ignore

            stripe.api_key = _stripe_secret()
            sess = stripe.checkout.Session.retrieve(session_id)
            verified_session = sess.id
            meta_oid = (sess.metadata or {}).get("order_id") or sess.client_reference_id
            if meta_oid and meta_oid != order_id:
                raise HTTPException(status_code=400, detail="Order mismatch")
            if sess.payment_status not in ("paid", "no_payment_required") and sess.status != "complete":
                if sess.payment_status != "paid":
                    return RedirectResponse(
                        url=f"/?payment=pending&order_id={order_id}",
                        status_code=303,
                    )
        except HTTPException:
            raise
        except Exception as exc:
            logger.warning("Stripe session verify failed: %s", exc)

    # In Stripe mode without verified session, refuse free mark-paid
    if stripe_configured() and not sandbox and not verified_session and not session_id:
        return RedirectResponse(
            url=f"/?payment=pending&order_id={order_id}",
            status_code=303,
        )

    row = _mark_order_paid(order_id, verified_session or session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Order not found")
    if row.pop("_newly_paid", True):
        await _send_order_confirmation_email(row)
        metrics.incr("checkout_paid")
        audit_log.record("checkout_paid", actor=str(row.get("user_email_or_phone") or ""), outcome="ok", meta={"order_id": order_id})
    return RedirectResponse(
        url=f"/?payment=success&order_id={order_id}&total={row['total_amount']}",
        status_code=303,
    )


def _webhook_event_seen(event_id: str) -> bool:
    if not event_id:
        return False
    try:
        ensure_orders_table_local()
        from services.db_schema import ensure_core_schema

        ensure_core_schema(get_conn)
        row = _orders_exec(
            "SELECT event_id FROM stripe_webhook_events WHERE event_id = ?",
            (event_id,),
            fetch="one",
        )
        return bool(row)
    except Exception:
        return False


def _webhook_event_mark(event_id: str, event_type: str = "") -> None:
    if not event_id:
        return
    try:
        _orders_exec(
            """
            INSERT INTO stripe_webhook_events (event_id, processed_at, event_type)
            VALUES (?, ?, ?)
            """,
            (event_id, _utc_now(), (event_type or "")[:80]),
            fetch="none",
        )
    except Exception:
        # Unique conflict = already processed
        pass


@router.post("/stripe/webhook")
async def stripe_webhook(request: Request):
    """Optional Stripe webhook — marks orders paid + sends Brevo receipt."""
    from services.audit_log import audit_log
    from services.edge_metrics import metrics
    from services.stripe_webhooks import parse_stripe_event

    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    secret = _stripe_webhook_secret()
    if not stripe_configured():
        return {"ok": True, "ignored": True}

    event, event_id = parse_stripe_event(
        payload=payload,
        signature=sig,
        webhook_secret=secret,
        stripe_secret=_stripe_secret(),
    )
    metrics.incr("webhook_received")

    if event_id and _webhook_event_seen(event_id):
        metrics.incr("webhook_deduped")
        return {"ok": True, "deduped": True}

    etype = event.get("type") if isinstance(event, dict) else getattr(event, "type", None)
    data_obj = event["data"]["object"] if isinstance(event, dict) else event.data.object
    if etype == "checkout.session.completed":
        if isinstance(data_obj, dict):
            oid = (data_obj.get("metadata") or {}).get("order_id") or data_obj.get("client_reference_id")
            sid = data_obj.get("id")
        else:
            oid = (getattr(data_obj, "metadata", None) or {}).get("order_id") or getattr(
                data_obj, "client_reference_id", None
            )
            sid = getattr(data_obj, "id", None)
        if oid:
            row = _mark_order_paid(str(oid), str(sid) if sid else None)
            if row and row.pop("_newly_paid", False):
                await _send_order_confirmation_email(row)
                metrics.incr("checkout_paid")
                audit_log.record(
                    "webhook_paid",
                    actor=str(row.get("user_email_or_phone") or ""),
                    outcome="ok",
                    meta={"order_id": str(oid), "event_id": event_id},
                )
    if event_id:
        _webhook_event_mark(event_id, str(etype or ""))
    return {"ok": True}


def _order_payload(row: Dict[str, Any]) -> Dict[str, Any]:
    items_raw = row.get("items_json") or "[]"
    try:
        items = json.loads(items_raw) if isinstance(items_raw, str) else items_raw
    except Exception:
        items = []
    return {
        "order_id": row.get("order_id"),
        "user_id": row.get("user_id") or "",
        "user_email_or_phone": row.get("user_email_or_phone"),
        "market_name": row.get("market_name"),
        "items": items,
        "total_amount": row.get("total_amount"),
        "currency": row.get("currency"),
        "payment_status": row.get("payment_status"),
        "stripe_session_id": row.get("stripe_session_id"),
        "fulfillment": row.get("fulfillment"),
        "payment_method": row.get("payment_method"),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


@router.get("/orders/mine")
def list_my_orders(
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    user = require_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    ensure_orders_table_local()
    rows = _orders_exec(
        """
        SELECT * FROM orders
        WHERE user_id = ? OR user_email_or_phone = ?
        ORDER BY created_at DESC
        """,
        (user["user_id"], user["email"]),
        fetch="all",
    ) or []
    if isinstance(rows, dict):
        rows = [rows]
    return {"ok": True, "orders": [_order_payload(r) for r in rows[:50]]}


@router.get("/orders/{order_id}")
def get_order(
    order_id: str,
    authorization: Optional[str] = Header(None),
    x_sparlio_token: Optional[str] = Header(None, alias="X-Sparlio-Token"),
):
    user = require_user(authorization=authorization, x_sparlio_token=x_sparlio_token)
    ensure_orders_table_local()
    row = _orders_exec(
        "SELECT * FROM orders WHERE order_id = ?",
        (order_id,),
        fetch="one",
    )
    if not row:
        raise HTTPException(status_code=404, detail="Not found")
    owner = (row.get("user_id") or "").strip()
    contact = (row.get("user_email_or_phone") or "").strip().lower()
    if owner not in (user["user_id"], user["email"]) and contact != user["email"]:
        raise HTTPException(status_code=403, detail="Kein Zugriff auf diese Bestellung.")
    return _order_payload(row)
