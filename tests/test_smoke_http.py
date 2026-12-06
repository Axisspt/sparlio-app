"""HTTP smoke tests for additive routes — no live AI keys required."""
from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("ADMIN_TOKEN", "test-admin-token-smoke")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402


class SmokeHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(main.app)

    def test_health_ok(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data.get("ok"))
        self.assertIn("providers", data)

    def test_ready_ok(self):
        res = self.client.get("/ready")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("ready", data)
        self.assertIn("checks", data)

    def test_public_config(self):
        res = self.client.get("/api/public-config")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data.get("chatPath"), "/api/chat")

    def test_edge_capabilities(self):
        res = self.client.get("/api/edge/capabilities")
        self.assertEqual(res.status_code, 200)
        self.assertIn("features", res.json())

    def test_admin_requires_token(self):
        res = self.client.get("/api/admin/status")
        self.assertIn(res.status_code, (401, 503))

    def test_admin_with_token(self):
        res = self.client.get(
            "/api/admin/status",
            headers={"X-Admin-Token": "test-admin-token-smoke"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json().get("ok"))

    def test_public_feedback(self):
        res = self.client.post(
            "/api/feedback",
            json={
                "message": "smoke test feedback",
                "rating": 5,
                "page": "test",
                "page_url": "http://test.local/?tab=test",
                "kind": "idea",
                "user_email": "tester@example.com",
                "screenshot": "",
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json().get("ok"))

    def test_security_headers_present(self):
        res = self.client.get("/health")
        self.assertEqual(res.headers.get("x-content-type-options"), "nosniff")

    def test_ops_backup_requires_auth(self):
        res = self.client.post("/api/ops/backup")
        self.assertIn(res.status_code, (401, 503))

    def test_admin_audit_with_token(self):
        res = self.client.get(
            "/api/admin/audit?limit=5",
            headers={"X-Admin-Token": "test-admin-token-smoke"},
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn("items", res.json())

    def test_auth_logout_ok(self):
        res = self.client.post("/api/auth/logout")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json().get("ok"))

    def test_payments_config(self):
        res = self.client.get("/api/payments/config")
        self.assertEqual(res.status_code, 200)
        self.assertIn("stripe_configured", res.json())


if __name__ == "__main__":
    unittest.main()
