"""Fast local AI path — no network."""
from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from services.fast_ai import try_fast_reply


class FastAiTests(unittest.TestCase):
    def test_help_einleitung(self):
        hit = try_fast_reply("Was ist Sparlio? Kurze Einleitung bitte", mode="help", lang="de")
        self.assertIsNotNone(hit)
        reply, engine = hit
        self.assertIn("Sparlio", reply)
        self.assertTrue(engine.startswith("fast"))

    def test_recipe_greeting(self):
        hit = try_fast_reply("Hallo", mode="recipe", lang="de")
        self.assertIsNotNone(hit)
        self.assertIn("Gericht", hit[0])

    def test_recipe_staple(self):
        hit = try_fast_reply("Rezept für Spaghetti Aglio e Olio", mode="recipe", lang="de")
        self.assertIsNotNone(hit)
        self.assertIn("[[INGREDIENTS]]", hit[0])

    def test_long_message_skips(self):
        hit = try_fast_reply("x" * 1000, mode="recipe", lang="de")
        self.assertIsNone(hit)


if __name__ == "__main__":
    unittest.main()
