import calendar
import secrets
from datetime import datetime, timedelta
from fastapi import APIRouter
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

router = APIRouter()


def add_months_safe(dt: datetime, months: int) -> datetime:
    if months <= 0:
        return dt
    month_index = (dt.month - 1) + months
    year = dt.year + (month_index // 12)
    month = (month_index % 12) + 1
    max_day = calendar.monthrange(year, month)[1]
    day = min(dt.day, max_day)
    return dt.replace(year=year, month=month, day=day)


def compute_next_run(run_date_str: str, repeat_days: int, repeat_months: int) -> str:
    try:
        dt = datetime.strptime(run_date_str, "%Y-%m-%d")
    except ValueError:
        return run_date_str
    if repeat_months and int(repeat_months) > 0:
        dt = add_months_safe(dt, int(repeat_months))
    if repeat_days and int(repeat_days) > 0:
        dt = dt + timedelta(days=int(repeat_days))
    return dt.strftime("%Y-%m-%d")


def ensure_routines_tables(db_fn):
    conn = db_fn()
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS routine_settings (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        track_enabled INTEGER DEFAULT 0
    )""")
    cur.execute("INSERT OR IGNORE INTO routine_settings (id, track_enabled) VALUES (1, 0)")

    cur.execute("""CREATE TABLE IF NOT EXISTS routines_v2 (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        items_text TEXT NOT NULL,
        preferred_shop TEXT DEFAULT 'REWE',
        run_date TEXT NOT NULL,
        run_time TEXT NOT NULL,
        repeat_days INTEGER DEFAULT 14,
        repeat_months INTEGER DEFAULT 0,
        consume_days_per_unit INTEGER DEFAULT 7,
        est_unit_price REAL DEFAULT 2.49,
        fulfillment_type TEXT DEFAULT 'Abholung',
        payment_method TEXT DEFAULT 'PayPal',
        delivery_address TEXT DEFAULT '',
        active INTEGER DEFAULT 1,
        last_run TEXT DEFAULT ''
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS routine_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        routine_id INTEGER,
        item_name TEXT NOT NULL,
        qty_units INTEGER DEFAULT 1,
        shop_name TEXT DEFAULT 'REWE',
        est_price_eur REAL DEFAULT 2.49,
        logged_at TEXT NOT NULL
    )""")

    cur.execute("SELECT COUNT(*) AS c FROM routines_v2")
    if cur.fetchone()["c"] == 0:
        today = datetime.now().strftime("%Y-%m-%d")
        cur.execute("""INSERT INTO routines_v2
            (title, items_text, preferred_shop, run_date, run_time, repeat_days, repeat_months, consume_days_per_unit, est_unit_price, fulfillment_type, payment_method, delivery_address, active, last_run)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, '')""",
            ("REWE Routine", "Vollmilch, Eier, Haferflocken", "REWE", today, "18:00", 14, 0, 7, 2.49, "Abholung", "PayPal", ""))
    conn.commit()
    conn.close()


class RoutineCreateIn(BaseModel):
    title: str = ""
    items_text: str
    preferred_shop: str = "REWE"
    run_date: str = ""
    run_time: str = "18:00"
    repeat_days: int = 14
    repeat_months: int = 0
    consume_days_per_unit: int = 7
    est_unit_price: float = 2.49
    fulfillment_type: str = "Abholung"
    payment_method: str = "PayPal"
    delivery_address: str = ""


class TrackingToggleIn(BaseModel):
    enabled: bool


class RestockAddIn(BaseModel):
    item_name: str
    shop_name: str = "REWE"
    est_price_eur: float = 2.49
    create_order: bool = False
    fulfillment_type: str = "Abholung"
    payment_method: str = "PayPal"
    delivery_address: str = ""


def _build_suggestions(conn):
    rows = [dict(r) for r in conn.execute("SELECT * FROM routines_v2 WHERE active=1").fetchall()]
    suggestions = []
    now = datetime.now()
    for r in rows:
        pace_days = max(1, int(r.get("consume_days_per_unit") or 7))
        last_dt = None
        if r.get("last_run"):
            for fmt in ("%Y-%m-%d %H:%M", "%d.%m. %H:%M"):
                try:
                    last_dt = datetime.strptime(r["last_run"], fmt)
                    if fmt == "%d.%m. %H:%M":
                        last_dt = last_dt.replace(year=now.year)
                    break
                except ValueError:
                    pass
        days_since = (now - last_dt).days if last_dt else pace_days
        due_soon = days_since >= max(1, pace_days - 1)
        items = [x.strip() for x in (r.get("items_text") or "").split(",") if x.strip()]
        for it in items:
            suggestions.append({
                "routine_id": r["id"],
                "routine_title": r["title"],
                "item_name": it,
                "shop_name": r.get("preferred_shop") or "REWE",
                "est_unit_price_eur": round(float(r.get("est_unit_price") or 2.49), 2),
                "pace_days": pace_days,
                "days_since_last": days_since,
                "likely_missing": due_soon
            })
    suggestions.sort(key=lambda x: (0 if x["likely_missing"] else 1, -x["days_since_last"]))
    return suggestions[:8]


def _build_monthly_report(conn):
    row = conn.execute("SELECT track_enabled FROM routine_settings WHERE id=1").fetchone()
    enabled = bool(row and row["track_enabled"] == 1)
    if not enabled:
        return {"tracking_enabled": False}

    month_prefix = datetime.now().strftime("%Y-%m")
    logs = [dict(r) for r in conn.execute(
        "SELECT * FROM routine_logs WHERE logged_at LIKE ? ORDER BY id DESC", (f"{month_prefix}%",)
    ).fetchall()]

    by_item = {}
    by_shop = {}
    total_spend = 0.0
    total_units = 0

    for lg in logs:
        item = lg["item_name"]
        shop = lg["shop_name"] or "Markt"
        units = int(lg.get("qty_units") or 1)
        price = float(lg.get("est_price_eur") or 0.0)
        line_cost = round(units * price, 2)

        total_units += units
        total_spend = round(total_spend + line_cost, 2)

        if item not in by_item:
            by_item[item] = {"item_name": item, "units": 0, "spend_eur": 0.0}
        by_item[item]["units"] += units
        by_item[item]["spend_eur"] = round(by_item[item]["spend_eur"] + line_cost, 2)

        if shop not in by_shop:
            by_shop[shop] = {"shop_name": shop, "units": 0, "spend_eur": 0.0}
        by_shop[shop]["units"] += units
        by_shop[shop]["spend_eur"] = round(by_shop[shop]["spend_eur"] + line_cost, 2)

    top_items = sorted(by_item.values(), key=lambda x: (-x["units"], -x["spend_eur"]))
    top_shops = sorted(by_shop.values(), key=lambda x: -x["spend_eur"])

    return {
        "tracking_enabled": True,
        "month": month_prefix,
        "total_units": total_units,
        "total_spend_eur": round(total_spend, 2),
        "top_items": top_items,
        "top_shops": top_shops,
        "entries_count": len(logs)
    }


def register_routines(app, db_fn, all_items_fn):
    ensure_routines_tables(db_fn)

    @router.get("/routines-widget", response_class=HTMLResponse)
    def routines_widget_page():
        with open("routines_widget.html", "r", encoding="utf-8") as f:
            return f.read()

    @router.get("/api/routines-v2")
    def get_routines_v2():
        conn = db_fn()
        routines = [dict(r) for r in conn.execute("SELECT * FROM routines_v2 ORDER BY id DESC").fetchall()]
        suggestions = _build_suggestions(conn)
        report = _build_monthly_report(conn)
        conn.close()
        return {"routines": routines, "suggestions": suggestions, "report": report}

    @router.post("/api/routines-v2/tracking")
    def set_tracking(body: TrackingToggleIn):
        conn = db_fn()
        conn.execute("UPDATE routine_settings SET track_enabled=? WHERE id=1", (1 if body.enabled else 0,))
        conn.commit()
        report = _build_monthly_report(conn)
        conn.close()
        return {"ok": True, "report": report}

    @router.post("/api/routines-v2")
    def create_routine_v2(r: RoutineCreateIn):
        items_clean = r.items_text.strip()
        if not items_clean:
            return {"ok": False, "message": "Bitte Artikel eingeben."}
        shop = r.preferred_shop.strip() or "REWE"
        title = r.title.strip() or f"{shop} Routine"
        run_date = r.run_date.strip() or datetime.now().strftime("%Y-%m-%d")
        run_time = r.run_time.strip() or "18:00"

        conn = db_fn()
        conn.execute("""INSERT INTO routines_v2
            (title, items_text, preferred_shop, run_date, run_time, repeat_days, repeat_months, consume_days_per_unit, est_unit_price, fulfillment_type, payment_method, delivery_address, active, last_run)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, '')""",
            (title, items_clean, shop, run_date, run_time,
             max(0, int(r.repeat_days)), max(0, int(r.repeat_months)),
             max(1, int(r.consume_days_per_unit)), max(0.0, float(r.est_unit_price)),
             r.fulfillment_type, r.payment_method, r.delivery_address.strip()))
        conn.commit()
        routines = [dict(x) for x in conn.execute("SELECT * FROM routines_v2 ORDER BY id DESC").fetchall()]
        suggestions = _build_suggestions(conn)
        report = _build_monthly_report(conn)
        conn.close()
        return {"ok": True, "routines": routines, "suggestions": suggestions, "report": report}

    @router.post("/api/routines-v2/{rid}/toggle")
    def toggle_routine_v2(rid: int):
        conn = db_fn()
        conn.execute("UPDATE routines_v2 SET active = 1 - active WHERE id=?", (rid,))
        conn.commit()
        routines = [dict(x) for x in conn.execute("SELECT * FROM routines_v2 ORDER BY id DESC").fetchall()]
        conn.close()
        return {"ok": True, "routines": routines}

    @router.delete("/api/routines-v2/{rid}")
    def delete_routine_v2(rid: int):
        conn = db_fn()
        conn.execute("DELETE FROM routines_v2 WHERE id=?", (rid,))
        conn.commit()
        routines = [dict(x) for x in conn.execute("SELECT * FROM routines_v2 ORDER BY id DESC").fetchall()]
        conn.close()
        return {"ok": True, "routines": routines}

    @router.post("/api/routines-v2/{rid}/run")
    def run_routine_v2(rid: int, replace_list: bool = False, create_order: bool = False):
        conn = db_fn()
        row = conn.execute("SELECT * FROM routines_v2 WHERE id=?", (rid,)).fetchone()
        if not row:
            conn.close()
            return {"ok": False, "message": "Routine nicht gefunden."}
        rt = dict(row)
        parts = [p.strip() for p in (rt.get("items_text") or "").split(",") if p.strip()]
        if replace_list:
            conn.execute("DELETE FROM items")
        for p in parts:
            conn.execute("INSERT INTO items (name, qty, category, done) VALUES (?, '1x', 'ROUTINE', 0)", (p,))

        track_row = conn.execute("SELECT track_enabled FROM routine_settings WHERE id=1").fetchone()
        tracking_on = bool(track_row and track_row["track_enabled"] == 1)
        now_stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        unit_price = float(rt.get("est_unit_price") or 2.49)
        shop = rt.get("preferred_shop") or "REWE"

        if tracking_on:
            for p in parts:
                conn.execute("""INSERT INTO routine_logs
                    (routine_id, item_name, qty_units, shop_name, est_price_eur, logged_at)
                    VALUES (?, ?, 1, ?, ?, ?)""", (rid, p, shop, unit_price, now_stamp))

        order_code = None
        if create_order and parts:
            order_code = f"RTN-{secrets.randbelow(9000) + 1000}"
            total_eur = round(len(parts) * unit_price + (3.90 if rt.get("fulfillment_type") == "Lieferung" else 0.0), 2)
            exp = (datetime.now() + timedelta(hours=3)).strftime("%H:%M Uhr")
            conn.execute("""INSERT INTO orders
                (code, chain, branch, total_eur, fulfillment_type, payment_method, delivery_address, status, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (order_code, shop, f"Routine {rt['title']}", total_eur,
                 rt.get("fulfillment_type") or "Abholung", rt.get("payment_method") or "PayPal",
                 rt.get("delivery_address") or "", "Routine-Bestellung bereit", exp))

        next_date = compute_next_run(rt["run_date"], int(rt.get("repeat_days") or 0), int(rt.get("repeat_months") or 0))
        conn.execute("UPDATE routines_v2 SET last_run=?, run_date=? WHERE id=?", (now_stamp, next_date, rid))
        conn.commit()
        routines = [dict(x) for x in conn.execute("SELECT * FROM routines_v2 ORDER BY id DESC").fetchall()]
        suggestions = _build_suggestions(conn)
        report = _build_monthly_report(conn)
        conn.close()

        return {
            "ok": True,
            "order_code": order_code,
            "tracking_logged": tracking_on,
            "items": all_items_fn(),
            "routines": routines,
            "suggestions": suggestions,
            "report": report
        }

    @router.post("/api/routines-v2/restock-add")
    def restock_add(body: RestockAddIn):
        conn = db_fn()
        item_name = body.item_name.strip()
        if not item_name:
            conn.close()
            return {"ok": False, "message": "Kein Artikel angegeben."}
        shop = body.shop_name.strip() or "REWE"
        price = max(0.0, float(body.est_price_eur or 2.49))
        conn.execute("INSERT INTO items (name, qty, category, done) VALUES (?, '1x', 'VERBRAUCH', 0)", (item_name,))

        track_row = conn.execute("SELECT track_enabled FROM routine_settings WHERE id=1").fetchone()
        tracking_on = bool(track_row and track_row["track_enabled"] == 1)
        if tracking_on:
            conn.execute("""INSERT INTO routine_logs
                (routine_id, item_name, qty_units, shop_name, est_price_eur, logged_at)
                VALUES (NULL, ?, 1, ?, ?, ?)""",
                (item_name, shop, price, datetime.now().strftime("%Y-%m-%d %H:%M")))

        order_code = None
        if body.create_order:
            order_code = f"RST-{secrets.randbelow(9000) + 1000}"
            total_eur = round(price + (3.90 if body.fulfillment_type == "Lieferung" else 0.0), 2)
            exp = (datetime.now() + timedelta(hours=3)).strftime("%H:%M Uhr")
            conn.execute("""INSERT INTO orders
                (code, chain, branch, total_eur, fulfillment_type, payment_method, delivery_address, status, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (order_code, shop, "Verbrauchs-Nachkauf", total_eur,
                 body.fulfillment_type, body.payment_method, body.delivery_address.strip(),
                 "Nachkauf erstellt", exp))

        conn.commit()
        report = _build_monthly_report(conn)
        conn.close()
        return {"ok": True, "order_code": order_code, "items": all_items_fn(), "report": report}

    app.include_router(router)
