"""Creator desk gate — disabled without env secrets."""
from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


class CreatorGateTests(unittest.TestCase):
    def setUp(self):
        for k in (
            "CREATOR_EMAILS",
            "SPARLIO_CREATOR_EMAILS",
            "CREATOR_TOKEN",
            "SPARLIO_CREATOR_TOKEN",
            "CREATOR_DESK_PATH",
            "CREATOR_DESK_ENABLED",
        ):
            os.environ.pop(k, None)

    def test_disabled_without_secrets(self):
        from services.creator_gate import creator_features_enabled, desk_path

        self.assertFalse(creator_features_enabled())
        self.assertIsNone(desk_path())

    def test_enabled_with_email_derives_path(self):
        from services.creator_gate import creator_features_enabled, desk_path

        os.environ["CREATOR_EMAILS"] = "owner@example.com"
        self.assertTrue(creator_features_enabled())
        path = desk_path()
        self.assertIsNotNone(path)
        self.assertTrue(path.startswith("/ops-"))
        self.assertNotEqual(path, "/creator")

    def test_custom_path(self):
        from services.creator_gate import desk_path

        os.environ["CREATOR_EMAILS"] = "owner@example.com"
        os.environ["CREATOR_DESK_PATH"] = "/my-secret-console"
        self.assertEqual(desk_path(), "/my-secret-console")

    def test_blocks_obvious_path(self):
        from services.creator_gate import desk_path

        os.environ["CREATOR_EMAILS"] = "owner@example.com"
        os.environ["CREATOR_DESK_PATH"] = "/creator"
        path = desk_path()
        self.assertTrue(path.startswith("/ops-"))


class CreatorAbsentWithoutEnv(unittest.TestCase):
    def test_api_404_when_disabled(self):
        for k in ("CREATOR_EMAILS", "CREATOR_TOKEN", "CREATOR_DESK_PATH", "CREATOR_DESK_ENABLED"):
            os.environ.pop(k, None)
        # Import a fresh app module state is hard; assert gate alone + route file gated by main
        from services.creator_gate import api_enabled

        self.assertFalse(api_enabled())


if __name__ == "__main__":
    unittest.main()
