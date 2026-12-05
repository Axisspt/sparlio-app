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

    def test_builtin_creator_email(self):
        self.assertIn("sap.yubraj@gmail.com", creator_emails())
        self.assertTrue(is_creator_email("sap.yubraj@gmail.com"))
        self.assertTrue(is_creator_request(user_email="sap.yubraj@gmail.com"))
        self.assertFalse(is_creator_request(user_email="random@example.com"))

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
