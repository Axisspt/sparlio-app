"""Creator cockpit identity + route guards."""
from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient

from knowledge.creator_assistants import DEFAULT_CREATOR_EMAIL
from services.persona import is_creator_email, persona_overlay


class CreatorUnitTests(unittest.TestCase):
    def test_default_email(self):
        self.assertEqual(DEFAULT_CREATOR_EMAIL, "sap.yubraj@gmail.com")
        self.assertTrue(is_creator_email(DEFAULT_CREATOR_EMAIL))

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

    def test_creator_inbox_requires_auth(self):
        r = self.client.get("/api/creator/inbox")
        self.assertIn(r.status_code, (401, 403, 422))


if __name__ == "__main__":
    unittest.main()
