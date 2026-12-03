import os
import re
import time
import hmac
import hashlib
import secrets
import sqlite3
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/auth", tags=["auth"])

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
SQLITE_PATH = "sparlio_auth.db"

# --- DATABASE ABSTRACTION (Postgres on Render OR SQLite locally) ---
def get_conn():
    if DATABASE_URL.startswith("postgres"):
        import psycopg2
        return psycopg2.connect(DATABASE_URL)
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    is_pg = DATABASE_URL.startswith("postgres")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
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
    """)
    conn.commit()
    cur.close()
    conn.close()

init_db()

def db_exec(query: str, params: tuple = (), fetch: str = "none"):
    is_pg = DATABASE_URL.startswith("postgres")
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
    conn.commit()
    cur.close()
    conn.close()
    return res

# --- PASSWORD HASHING (PBKDF2-SHA256, zero extra dependencies) ---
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

# --- REAL EMAIL SENDER (Brevo / Resend / Console Dev Fallback) ---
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

    # Dev fallback so you can test locally before adding an email API key
    print(f"\n[SPARLIO EMAIL -> {to_email}] {subject}\n{text_body}\n", flush=True)
    return "console"

# --- SCHEMAS ---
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
    email: str
    address: str

# --- ENDPOINTS ---
@router.post("/signup")
async def signup(req: SignupReq):
    email = req.email.strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(400, "Ungültige E-Mail-Adresse.")
    if len(req.password) < 6:
        raise HTTPException(400, "Passwort muss mindestens 6 Zeichen lang sein.")

    code = f"{secrets.randbelow(900000) + 100000}"
    expires = int(time.time()) + 600
    p_hash = hash_password(req.password)

    existing = db_exec("SELECT email, verified FROM users WHERE email = ?", (email,), fetch="one")
    if existing and existing["verified"] == 1:
        raise HTTPException(400, "Diese E-Mail ist bereits registriert.")

    if existing:
        db_exec(
            "UPDATE users SET name=?, pass_hash=?, otp_code=?, otp_expires=?, otp_purpose='verify' WHERE email=?",
            (req.name.strip(), p_hash, code, expires, email),
        )
    else:
        db_exec(
            "INSERT INTO users (email, name, pass_hash, verified, otp_code, otp_expires, otp_purpose) VALUES (?, ?, ?, 0, ?, ?, 'verify')",
            (email, req.name.strip(), p_hash, code, expires),
        )

    channel = await send_email(
        email,
        f"Dein sparlio. Bestätigungscode: {code}",
        f"<h2>Willkommen bei sparlio., {req.name}!</h2><p>Dein 6-stelliger Bestätigungscode lautet:</p><h1 style='letter-spacing:4px'>{code}</h1><p>Gültig für 10 Minuten.</p>",
        f"Hallo {req.name}, dein sparlio. Bestätigungscode lautet: {code} (10 Min. gültig).",
    )
    return {"ok": True, "delivery": channel, "dev_hint": code if channel == "console" else None}

@router.post("/verify")
async def verify_email(req: VerifyReq):
    email = req.email.strip().lower()
    user = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if not user:
        raise HTTPException(404, "Konto nicht gefunden.")
    if user["otp_purpose"] != "verify" or user["otp_code"] != req.code.strip():
        raise HTTPException(400, "Falscher Bestätigungscode.")
    if int(time.time()) > int(user["otp_expires"]):
        raise HTTPException(400, "Code abgelaufen. Bitte neu anfordern.")

    db_exec("UPDATE users SET verified=1, otp_code='', otp_expires=0, otp_purpose='' WHERE email=?", (email,))
    return {"ok": True, "user": {"name": user["name"], "email": user["email"], "address": user["address"]}}

@router.post("/login")
async def login(req: LoginReq):
    email = req.email.strip().lower()
    user = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if not user or not verify_password(req.password, user["pass_hash"]):
        raise HTTPException(401, "E-Mail oder Passwort falsch.")
    if user["verified"] != 1:
        raise HTTPException(403, "Bitte bestätige zuerst deine E-Mail-Adresse mit dem 6-stelligen Code.")
    return {"ok": True, "user": {"name": user["name"], "email": user["email"], "address": user["address"]}}

@router.post("/forgot-password")
async def forgot_password(req: ForgotReq):
    email = req.email.strip().lower()
    user = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if not user:
        raise HTTPException(404, "Kein Konto mit dieser E-Mail gefunden.")

    code = f"{secrets.randbelow(900000) + 100000}"
    expires = int(time.time()) + 600
    db_exec("UPDATE users SET otp_code=?, otp_expires=?, otp_purpose='reset' WHERE email=?", (code, expires, email))

    channel = await send_email(
        email,
        f"sparlio. Passwort zurücksetzen – Code: {code}",
        f"<h2>Passwort zurücksetzen</h2><p>Dein Code zum Zurücksetzen deines sparlio.-Passworts:</p><h1 style='letter-spacing:4px'>{code}</h1><p>Gültig für 10 Minuten.</p>",
        f"Dein sparlio. Reset-Code lautet: {code} (10 Min. gültig).",
    )
    return {"ok": True, "delivery": channel, "dev_hint": code if channel == "console" else None}

@router.post("/reset-password")
async def reset_password(req: ResetReq):
    email = req.email.strip().lower()
    if len(req.new_password) < 6:
        raise HTTPException(400, "Neues Passwort muss mindestens 6 Zeichen haben.")
    user = db_exec("SELECT * FROM users WHERE email = ?", (email,), fetch="one")
    if not user or user["otp_purpose"] != "reset" or user["otp_code"] != req.code.strip():
        raise HTTPException(400, "Ungültiger Reset-Code.")
    if int(time.time()) > int(user["otp_expires"]):
        raise HTTPException(400, "Reset-Code ist abgelaufen.")

    p_hash = hash_password(req.new_password)
    db_exec("UPDATE users SET pass_hash=?, verified=1, otp_code='', otp_expires=0, otp_purpose='' WHERE email=?", (p_hash, email))

    # Send real confirmation email that password was changed
    await send_email(
        email,
        "Sicherheitshinweis: Dein sparlio.-Passwort wurde geändert",
        f"<h2>Passwort erfolgreich geändert</h2><p>Hallo {user['name']},</p><p>dein Passwort für <strong>{email}</strong> wurde gerade erfolgreich geändert.</p><p>Falls du das nicht warst, setze dein Passwort bitte sofort zurück.</p>",
        f"Hallo {user['name']}, dein sparlio.-Passwort für {email} wurde gerade geändert.",
    )
    return {"ok": True}

@router.post("/address")
async def save_address(req: AddressReq):
    email = req.email.strip().lower()
    db_exec("UPDATE users SET address=? WHERE email=?", (req.address.strip(), email))
    return {"ok": True}
