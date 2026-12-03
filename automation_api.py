import secrets
from datetime import datetime, timedelta
from fastapi import APIRouter
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

router = APIRouter()


def ensure_automation_tables(db_fn):
    conn = db_fn()
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS automations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        items_text TEXT NOT NULL,
        preferred_shop TEXT DEFAULT 'REWE',
        mode TEXT DEFAULT 'list_and_order',
        fulfillment_type TEXT DEFAULT 'Abholung',
        payment_method TEXT DEFAULT 'PayPal',
        delivery_address TEXT DEFAULT '',
        run_date TEXT NOT NULL,
        run_time TEXT NOT NULL,
        repeat_days INTEGER DEFAULT 7,
        active INTEGER DEFAULT 1,
        last_run TEXT DEFAULT ''
    )""")
    cur.execute("SELECT COUNT(*) AS c FROM automations")
    if cur.fetchone()["c"] == 0:
        today = datetime.now().strftime("%Y-%m-%d")
        cur.execute("""INSERT INTO automations
            (title, items_text, preferred_shop, mode, fulfillment_type, payment_method, delivery_address, run_date, run_time, repeat_days, active, last_run)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, '')""",
            ("Wochen-Nachschub", "Vollmilch, Eier, Haferflocken, Bananen", "REWE", "list_and_order", "Abholung", "Klarna", "", today, "18:00", 7))
    conn.commit()
    conn.close()


class AutomationIn(BaseModel):
    title: str
    items_text: str
    preferred_shop: str = "REWE"
    mode: str = "list_and_order"
    fulfillment_type: str = "Abholung"
    payment_method: str = "PayPal"
    delivery_address: str = ""
    run_date: str
    run_time: str
    repeat_days: int = 7


def register_automation(app, db_fn, all_items_fn):
    ensure_automation_tables(db_fn)

    @router.get("/automation", response_class=HTMLResponse)
    def automation_page():
        with open("automation.html", "r", encoding="utf-8") as f:
            return f.read()

    @router.get("/api/automations")
    def list_automations():
        conn = db_fn()
        rows = [dict(r) for r in conn.execute("SELECT * FROM automations ORDER BY id DESC").fetchall()]
        conn.close()
        return {"automations": rows}

    @router.post("/api/automations")
    def create_automation(a: AutomationIn):
        conn = db_fn()
        conn.execute("""INSERT INTO automations
            (title, items_text, preferred_shop, mode, fulfillment_type, payment_method, delivery_address, run_date, run_time, repeat_days, active, last_run)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, '')""",
            (a.title.strip() or "Geplanter Einkauf", a.items_text.strip(), a.preferred_shop.strip() or "REWE",
             a.mode, a.fulfillment_type, a.payment_method, a.delivery_address.strip(),
             a.run_date.strip(), a.run_time.strip(), max(0, int(a.repeat_days))))
        conn.commit()
        rows = [dict(r) for r in conn.execute("SELECT * FROM automations ORDER BY id DESC").fetchall()]
        conn.close()
        return {"ok": True, "automations": rows}

    @router.post("/api/automations/{aid}/toggle")
    def toggle_automation(aid: int):
        conn = db_fn()
        conn.execute("UPDATE automations SET active = 1 - active WHERE id=?", (aid,))
        conn.commit()
        rows = [dict(r) for r in conn.execute("SELECT * FROM automations ORDER BY id DESC").fetchall()]
        conn.close()
        return {"ok": True, "automations": rows}

    @router.delete("/api/automations/{aid}")
    def delete_automation(aid: int):
        conn = db_fn()
        conn.execute("DELETE FROM automations WHERE id=?", (aid,))
        conn.commit()
        rows = [dict(r) for r in conn.execute("SELECT * FROM automations ORDER BY id DESC").fetchall()]
        conn.close()
        return {"ok": True, "automations": rows}

    @router.post("/api/automations/{aid}/run")
    def run_automation(aid: int, replace_list: bool = False):
        conn = db_fn()
        row = conn.execute("SELECT * FROM automations WHERE id=?", (aid,)).fetchone()
        if not row:
            conn.close()
            return {"ok": False, "message": "Automation nicht gefunden."}
        a = dict(row)
        parts = [p.strip() for p in a["items_text"].split(",") if p.strip()]
        if replace_list:
            conn.execute("DELETE FROM items")
        for p in parts:
            conn.execute("INSERT INTO items (name, qty, category, done) VALUES (?, '1x', 'AUTO', 0)", (p,))

        order_code = None
        est_total = round(max(1, len(parts)) * 2.49 + (3.90 if a["fulfillment_type"] == "Lieferung" else 0.0), 2)
        if a["mode"] == "list_and_order":
            order_code = f"AUTO-{secrets.randbelow(9000) + 1000}"
            exp = (datetime.now() + timedelta(hours=3)).strftime("%H:%M Uhr")
            conn.execute("""INSERT INTO orders
                (code, chain, branch, total_eur, fulfillment_type, payment_method, delivery_address, status, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (order_code, a["preferred_shop"], f"Geplant {a['run_date']} {a['run_time']}",
                 est_total, a["fulfillment_type"], a["payment_method"], a["delivery_address"],
                 f"Auto-{a['fulfillment_type']} geplant", exp))

        now_label = datetime.now().strftime("%d.%m. %H:%M")
        next_date = a["run_date"]
        if int(a["repeat_days"]) > 0:
            try:
                dt = datetime.strptime(a["run_date"], "%Y-%m-%d") + timedelta(days=int(a["repeat_days"]))
                next_date = dt.strftime("%Y-%m-%d")
            except ValueError:
                pass

        conn.execute("UPDATE automations SET last_run=?, run_date=? WHERE id=?", (now_label, next_date, aid))
        conn.commit()
        conn.close()
        return {
            "ok": True,
            "order_code": order_code,
            "preferred_shop": a["preferred_shop"],
            "items": all_items_fn()
        }

    app.include_router(router)
