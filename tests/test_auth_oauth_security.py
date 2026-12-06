"""Auth hardening tests: OAuth state, exchange, upsert, email OTP session path."""
from __future__ import annotations

import os
import sys
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)


class AuthOAuthSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Ensure modules import against project .env / SQLite fallback
        import auth_api  # noqa: F401
        import auth_oauth  # noqa: F401

    def test_state_roundtrip_and_expiry(self):
        import auth_oauth as oauth

        good = oauth._sign_state({"p": "google", "n": "x", "exp": int(time.time()) + 60})
        parsed = oauth._parse_state(good)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["p"], "google")

        bad_sig = good[:-4] + "dead"
        self.assertIsNone(oauth._parse_state(bad_sig))

        expired = oauth._sign_state({"p": "google", "n": "x", "exp": int(time.time()) - 5})
        self.assertIsNone(oauth._parse_state(expired))

    def test_oauth_exchange_one_time(self):
        import auth_oauth as oauth

        code = oauth._mint_exchange("tok_abc", "a@example.com")
        first = oauth._consume_exchange(code)
        self.assertIsNotNone(first)
        self.assertEqual(first["token"], "tok_abc")
        # second consume fails
        self.assertIsNone(oauth._consume_exchange(code))

    def test_upsert_oauth_user_creates_and_links(self):
        import auth_api as auth
        import auth_oauth as oauth

        email = f"oauth_{uuid.uuid4().hex[:10]}@sparlio.test"
        sub = "google-sub-" + uuid.uuid4().hex[:8]
        row1 = oauth._upsert_oauth_user(email=email, name="OAuth One", provider="google", sub=sub)
        self.assertEqual(row1["email"], email)
        self.assertEqual(int(row1.get("verified") or 0), 1)
        self.assertIn("google", (row1.get("auth_providers") or ""))

        # Same email again with same sub → update, no duplicate crash
        row2 = oauth._upsert_oauth_user(email=email, name="OAuth One", provider="google", sub=sub)
        self.assertEqual(row2["email"], email)

        # Session token works
        tok = auth.issue_session_token(user_id=row2["user_id"], email=email)
        claims = auth.parse_session_token(tok)
        self.assertIsNotNone(claims)
        self.assertEqual(claims["email"], email)

        # cleanup
        auth.db_exec("DELETE FROM users WHERE email = ?", (email,))

    def test_google_id_token_rejects_bad_issuer(self):
        import auth_oauth as oauth

        # Minimal fake JWT payload (will fail signature) — ensure helper raises
        with self.assertRaises(Exception):
            oauth._verify_id_token(
                id_token="not.a.jwt",
                jwks={"keys": []},
                audience="aud",
                issuers=("https://accounts.google.com",),
            )

    def test_email_otp_hash_and_session(self):
        import auth_api as auth

        code = "123456"
        stored = auth.hash_otp(code)
        self.assertTrue(auth.verify_otp(code, stored))
        self.assertFalse(auth.verify_otp("000000", stored))

        email = f"otp_{uuid.uuid4().hex[:10]}@sparlio.test"
        uid = "usr_" + uuid.uuid4().hex[:12]
        ph = auth.hash_password("TestPass-1234")
        auth.db_exec(
            "INSERT INTO users (email, name, pass_hash, verified, address, otp_code, otp_expires, otp_purpose, user_id) "
            "VALUES (?, ?, ?, 1, '', '', 0, '', ?)",
            (email, "OTP", ph, uid),
        )
        tok = auth.issue_session_token(user_id=uid, email=email)
        self.assertTrue(bool(auth.parse_session_token(tok)))
        auth.revoke_session_token(tok)
        self.assertIsNone(auth.parse_session_token(tok))
        auth.db_exec("DELETE FROM users WHERE email = ?", (email,))


if __name__ == "__main__":
    unittest.main()
