"""Sparlio persona resolver tests."""
from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from services.persona import is_creator_request, match_persona_fast, who_am_i_reply


class PersonaTests(unittest.TestCase):
    def test_public_who(self):
        text = who_am_i_reply(creator_mode=False, lang="de")
        self.assertIn("Sparlio", text)

    def test_creator_who(self):
        text = who_am_i_reply(creator_mode=True, lang="en")
        self.assertIn("co-builder", text.lower())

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
