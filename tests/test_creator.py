"""Creator cockpit identity + route guards."""
from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Enable desk for API tests before app import
os.environ["CREATOR_EMAILS"] = "owner@example.com"
os.environ["CREATOR_DESK_PATH"] = "/ops-test-desk"

from fastapi.testclient import TestClient

from services.persona import is_creator_email, persona_overlay


class CreatorUnitTests(unittest.TestCase):
    def test_env_creator_email(self):
        self.assertTrue(is_creator_email("owner@example.com"))
        self.assertFalse(is_creator_email("other@example.com"))

    def test_dual_overlay(self):
        text = persona_overlay(creator_mode=True, assistant="both")
        self.assertIn("Sparlio Ops", text)
        self.assertIn("Sparlio Product", text)
        self.assertIn("Boss protocol", text)

    def test_ops_only_overlay(self):
        text = persona_overlay(creator_mode=True, assistant="ops")
        self.assertIn("Sparlio Ops", text)
        self.assertNotIn("Sparlio Product (experience)", text)


class CreatorApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["CREATOR_EMAILS"] = "owner@example.com"
        os.environ["CREATOR_DESK_PATH"] = "/ops-test-desk"
        # Re-import main after env so router mounts (if already imported, best-effort)
        import importlib

        import main as main_mod

        importlib.reload(main_mod)
        cls.client = TestClient(main_mod.app)
        cls.desk = "/ops-test-desk"

    def test_creator_status_requires_auth(self):
        r = self.client.get("/api/creator/status")
        self.assertIn(r.status_code, (401, 403, 422))

    def test_creator_inquiries_requires_auth(self):
        r = self.client.get("/api/creator/inquiries")
        self.assertIn(r.status_code, (401, 403, 422))

    def test_creator_inbox_requires_auth(self):
        r = self.client.get("/api/creator/inbox")
        self.assertIn(r.status_code, (401, 403, 422))

    def test_legacy_creator_path_404(self):
        r = self.client.get("/creator")
        self.assertEqual(r.status_code, 404)

    def test_secret_desk_path_ok(self):
        r = self.client.get(self.desk)
        self.assertEqual(r.status_code, 200)


if __name__ == "__main__":
    unittest.main()
