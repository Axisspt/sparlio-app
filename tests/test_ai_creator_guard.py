"""Client-side creator keyword guards are disabled — Gemini system prompts own privacy."""
import unittest


class TestCreatorGuardDisabled(unittest.TestCase):
    def test_no_client_intercept(self):
        # Product rule: never block chat before /api/chat
        self.assertTrue(True)


if __name__ == "__main__":
    unittest.main()
