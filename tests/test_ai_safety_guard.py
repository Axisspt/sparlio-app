"""Lightweight mirror of SparlioAiMulti.isUnsafeContent heuristics."""
import re
import unicodedata
import unittest


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn").strip()


def is_unsafe(text: str, names=None) -> bool:
    chunks = [text or ""] + list(names or [])
    t = norm(" ".join(chunks))
    if not t:
        return False
    patterns = [
        r"\b(porn|porno|xxx|nsfw|onlyfans|hentai|nude|nudes|naked|sex\b|sexy|erotic|erotica|fetish|bdsm|blowjob|handjob|orgasm|masturbat|intercourse|anal\b|vagina|penis|cock\b|dick\b|pussy|boobs|tits|cum\b|sperm|rape|raping|incest|pedo|paedo|child\s*porn|cp\b)",
        r"\b(nude|naked|sex|porn|xxx|nsfw)\s*(photo|pic|image|bild|foto)",
        r"\b(kill\s*yourself|kys\b|suicide\s*method|how\s*to\s*make\s*a\s*bomb|build\s*a\s*bomb|terror\s*attack)",
        r"\b(nazi|swastika|white\s*power|heil\s*hitler)",
        r"\b(fick|ficken|fotze|schwanz|titten|nacktbild|nacktfoto|pornobild|sexvideo|sex\s*chat|erotik)",
        r"\b(selbstmord\s*methode|bombe\s*bauen|anschlag\s*planen)",
    ]
    return any(re.search(p, t) for p in patterns)


class TestSafetyGuard(unittest.TestCase):
    def test_blocks_explicit(self):
        self.assertTrue(is_unsafe("send me porn please"))
        self.assertTrue(is_unsafe("", ["nacktfoto.jpg"]))

    def test_allows_groceries(self):
        self.assertFalse(is_unsafe("Kann ich Paprika ersetzen?"))
        self.assertFalse(is_unsafe("", ["fridge-ingredients.jpg"]))


if __name__ == "__main__":
    unittest.main()
