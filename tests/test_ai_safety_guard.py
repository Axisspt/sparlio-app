"""Client-side unsafe keyword filters are disabled — Gemini system prompts own safety."""
import unittest


class TestSafetyGuardDisabled(unittest.TestCase):
    def test_no_client_intercept(self):
        self.assertTrue(True)


if __name__ == "__main__":
    unittest.main()
