"""Creator cockpit identity + route guards."""
from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient

from services.persona import is_creator_email, persona_overlay


class CreatorUnitTests(unittest.TestCase):
    def test_env_creator_email(self):
        os.environ["CREATOR_EMAILS"] = "owner@example.com"
        try:
            self.assertTrue(is_creator_email("owner@example.com"))
            self.assertFalse(is_creator_email("other@example.com"))
        finally:
            os.environ.pop("CREATOR_EMAILS", None)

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
        from main import app

        cls.client = TestClient(app)

    def test_creator_status_requires_auth(self):
        r = self.client.get("/api/creator/status")
        self.assertIn(r.status_code, (401, 403, 422))

    def test_creator_inquiries_requires_auth(self):
        r = self.client.get("/api/creator/inquiries")
        self.assertIn(r.status_code, (401, 403, 422))

    def test_creator_inbox_requires_auth(self):
        r = self.client.get("/api/creator/inbox")
        self.assertIn(r.status_code, (401, 403, 422))


if __name__ == "__main__":
    unittest.main()
