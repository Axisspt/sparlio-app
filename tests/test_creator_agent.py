"""Programmed creator agent — inbox/send intents without AI API."""
from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from services.creator_agent import parse_local_intent
from services.creator_mail import formal_letter


class CreatorMailTests(unittest.TestCase):
    def test_formal_letter_en(self):
        plain, html = formal_letter(body="We fixed the Liste glitch.", name="Alex", lang="en")
        self.assertIn("Dear Alex,", plain)
        self.assertIn("Yours sincerely,", plain)
        self.assertIn("Creator", plain)
        self.assertIn("Dear Alex,", html)


class CreatorIntentTests(unittest.TestCase):
    def test_inbox(self):
        self.assertEqual(parse_local_intent("show inbox")["intent"], "inbox")
        self.assertEqual(parse_local_intent("report")["intent"], "inbox")

    def test_systems(self):
        self.assertEqual(parse_local_intent("systems")["intent"], "systems")
        self.assertEqual(parse_local_intent("jarvis")["intent"], "systems")

    def test_prioritize_draft(self):
        self.assertEqual(parse_local_intent("prioritize")["intent"], "prioritize")
        self.assertEqual(parse_local_intent("draft T-ABC123DEF0")["id"], "T-ABC123DEF0")

    def test_send_ticket(self):
        hit = parse_local_intent("send T-ABC123DEF0: Thanks, fixed.")
        self.assertEqual(hit["intent"], "send")
        self.assertEqual(hit["id"], "T-ABC123DEF0")
        self.assertIn("Thanks", hit["answer"])

    def test_send_email(self):
        hit = parse_local_intent("send to user@example.com: Hello there")
        self.assertEqual(hit["intent"], "send")
        self.assertEqual(hit["email"], "user@example.com")

    def test_help(self):
        self.assertEqual(parse_local_intent("help")["intent"], "help")
        self.assertEqual(parse_local_intent("capabilities")["intent"], "help")

    def test_freeform_falls_through(self):
        self.assertIsNone(parse_local_intent("brainstorm a new onboarding flow for Märkte"))


if __name__ == "__main__":
    unittest.main()
