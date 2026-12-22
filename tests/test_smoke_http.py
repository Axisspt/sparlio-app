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
                "page_url": "/about.html",
                "kind": "idea",
                "user_email": "tester@example.com",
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

    def test_home_still_serves_app(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn("sparlio-usability.js", res.text)
        self.assertIn("sparlio-usability-link.js", res.text)

    def test_usability_link_serves_same_app(self):
        home = self.client.get("/")
        linked = self.client.get("/usability")
        self.assertEqual(linked.status_code, 200)
        self.assertEqual(linked.text, home.text)
        self.assertIn("text/html", linked.headers.get("content-type", ""))

    def test_usability_qr_page_and_svg(self):
        page = self.client.get("/usability-qr")
        self.assertEqual(page.status_code, 200)
        self.assertIn("/usability", page.text)
        self.assertIn("/usability-qr.svg", page.text)
        self.assertNotIn("{{USABILITY_LINK}}", page.text)
        svg = self.client.get("/usability-qr.svg")
        self.assertEqual(svg.status_code, 200)
        self.assertIn("image/svg+xml", svg.headers.get("content-type", ""))
        self.assertIn("<svg", svg.text)

    def test_report_qr_and_both_links(self):
        page = self.client.get("/usability-report-qr")
        self.assertEqual(page.status_code, 200)
        self.assertIn("/usability-report", page.text)
        self.assertIn("/usability-report-qr.svg", page.text)
        self.assertNotIn("{{REPORT_LINK}}", page.text)
        svg = self.client.get("/usability-report-qr.svg")
        self.assertEqual(svg.status_code, 200)
        self.assertIn("image/svg+xml", svg.headers.get("content-type", ""))
        self.assertIn("<svg", svg.text)
        both = self.client.get("/usability-links")
        self.assertEqual(both.status_code, 200)
        self.assertIn("/usability", both.text)
        self.assertIn("/usability-report", both.text)
        self.assertIn("/usability-qr.svg", both.text)
        self.assertIn("/usability-report-qr.svg", both.text)
        self.assertNotIn("{{USABILITY_LINK}}", both.text)
        self.assertNotIn("{{REPORT_LINK}}", both.text)

    def test_usability_report_updates_without_personal_fields(self):
        before = self.client.get("/api/usability-report")
        self.assertEqual(before.status_code, 200)
        start = before.json()["participants"]
        posted = self.client.post(
            "/api/usability-test",
            json={
                "participant_id": "Secret Name",
                "completed": "yes",
                "tasks": [True, True, False, True, True, True, True, False, True],
                "q1": 5,
                "q2": 4,
                "q14": 5,
                "user_email": "hidden@example.com",
                "d1": "private note",
            },
        )
        self.assertEqual(posted.status_code, 200)
        page = self.client.get("/usability-report")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Live Excel Auswertung", page.text)
        self.assertIn("Aufgabentest", page.text)
        self.assertIn("Fragebogen", page.text)
        self.assertIn("Beispieldatensatz", page.text)
        self.assertIn("Maßnahmen", page.text)
        after = self.client.get("/api/usability-report")
        self.assertEqual(after.status_code, 200)
        data = after.json()
        self.assertEqual(data["baseline_participants"], 10)
        self.assertEqual(data["participants"], start + 1)
        self.assertEqual(data["live_participants"], data["participants"] - 10)
        self.assertGreaterEqual(data["tasks"][0]["successes"], 10)
        self.assertEqual(len(data["rows"]), data["participants"])
        self.assertEqual(data["rows"][0]["id"], "P01")
        self.assertEqual(data["rows"][0]["kind"], "beispiel")
        self.assertTrue(str(data["rows"][-1]["id"]).startswith("P"))
        self.assertEqual(data["rows"][-1]["kind"], "live")
        self.assertIn("simuliert", data["note"])
        blob = after.text
        self.assertNotIn("Secret Name", blob)
        self.assertNotIn("hidden@example.com", blob)
        self.assertNotIn("private note", blob)
        book = self.client.get("/api/usability-report.xlsx")
        self.assertEqual(book.status_code, 200)
        self.assertIn("spreadsheetml", book.headers.get("content-type", ""))
        self.assertNotIn(b"Secret Name", book.content)
        self.assertNotIn(b"hidden@example.com", book.content)


if __name__ == "__main__":
    unittest.main()
