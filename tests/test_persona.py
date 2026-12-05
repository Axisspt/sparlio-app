"""Sparlio persona resolver tests."""
from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from services.persona import (
    creator_emails,
    is_creator_email,
    is_creator_request,
    match_persona_fast,
    resolve_assistant_lane,
    who_am_i_reply,
)


class PersonaTests(unittest.TestCase):
    def test_public_who(self):
        text = who_am_i_reply(creator_mode=False, lang="de")
        self.assertIn("Sparlio", text)

    def test_creator_who(self):
        text = who_am_i_reply(creator_mode=True, lang="en")
        self.assertIn("boss", text.lower())
        self.assertIn("ops", text.lower())

    def test_creator_emails_from_env_only(self):
        os.environ.pop("CREATOR_EMAILS", None)
        os.environ.pop("SPARLIO_CREATOR_EMAILS", None)
        self.assertEqual(creator_emails(), [])
        self.assertFalse(is_creator_email("anyone@example.com"))
        os.environ["CREATOR_EMAILS"] = "boss@example.com, other@example.com"
        try:
            self.assertIn("boss@example.com", creator_emails())
            self.assertTrue(is_creator_request(user_email="boss@example.com"))
            self.assertFalse(is_creator_request(user_email="random@example.com"))
        finally:
            os.environ.pop("CREATOR_EMAILS", None)

    def test_no_hardcoded_creator_email_constant(self):
        # Guard: creator identity must come from env, not a DEFAULT_* email in source
        import pathlib

        root = pathlib.Path(ROOT)
        assistants = (root / "knowledge" / "creator_assistants.py").read_text(encoding="utf-8")
        self.assertNotIn("DEFAULT_CREATOR_EMAIL", assistants)
        persona = (root / "services" / "persona.py").read_text(encoding="utf-8")
        self.assertIn("CREATOR_EMAILS", persona)
        self.assertNotIn("built_in", persona)
        example = (root / ".env.example").read_text(encoding="utf-8")
        self.assertIn("NEVER commit", example)

    def test_assistant_lane(self):
        self.assertEqual(resolve_assistant_lane("@ops status"), "ops")
        self.assertEqual(resolve_assistant_lane("hello", "product"), "product")
        self.assertEqual(resolve_assistant_lane("report please"), "both")

    def test_creator_token(self):
        os.environ["CREATOR_TOKEN"] = "test-creator-token-xyz"
        try:
            self.assertTrue(is_creator_request(header_token="test-creator-token-xyz"))
            self.assertFalse(is_creator_request(header_token="nope"))
        finally:
            os.environ.pop("CREATOR_TOKEN", None)

    def test_fast_who(self):
        hit = match_persona_fast("Who are you?", creator_mode=False, lang="en")
        self.assertIsNotNone(hit)
        self.assertIn("Sparlio", hit[0])


if __name__ == "__main__":
    unittest.main()
