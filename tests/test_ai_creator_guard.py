"""Mirror of SparlioAiMulti creator/privacy tiers (JS) for regression checks."""
import re
import unicodedata
import unittest


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn").strip()


def is_general(text: str) -> bool:
    t = norm(text)
    patterns = [
        r"who (made|created|built|developed|designed) (you|this|sparlio)",
        r"who (are|is) (your|the) (creator|maker|developer|author)",
        r"who invented (you|sparlio)",
        r"why (did|was) (he|she|yubraj|your creator).*(make|creat|build|invent)",
        r"why (were|are) you (made|created|built)",
        r"why did (he|she|they) make you",
        r"wer hat (dich|dich denn|sparlio|diese app) (gemacht|erstellt|gebaut|entwickelt)",
        r"wer (hat|ist) (dich|dein|euren?) (gemacht|erschaffen|entwickelt|gebaut)",
        r"wer (ist|war) (dein|euer) (schopfer|macher|entwickler|erschaffer)",
        r"von wem (wurdest|bist) du",
        r"warum (hat|wurde).*(gemacht|gebaut|entwickelt|erschaffen)",
        r"who made sparlio",
        r"who created sparlio",
    ]
    return any(re.search(p, t) for p in patterns)


def is_personal(text: str) -> bool:
    t = norm(text)
    if re.search(r"\byubraj\s+sapkota\b", t):
        return True
    if re.search(r"\b(yubraj|yubi)\b", t) and not is_general(text):
        return True
    if re.search(r"\b(yubraj|yubi)\b", t) and re.search(
        r"(more|mehr|where|woher|about|uber|ueber|who is|wer ist|age|alter|live|wohn|from|background)",
        t,
    ):
        return True
    patterns = [
        r"tell me more about (him|her|the creator|your creator|yubraj|yubi)",
        r"where (is|are|does) (he|she|yubraj|yubi|your creator)",
        r"what (else )?about (yubraj|yubi|him|your creator)",
        r"erzahl mir mehr (uber|ueber) (yubraj|yubi|ihn|den erschaffer)",
        r"woher (kommt|ist) (yubraj|yubi|er)",
        r"wer ist (yubraj|yubi)",
        r"more about (the )?creator",
        r"uber (den )?erschaffer",
        r"about (the )?developer",
    ]
    return any(re.search(p, t) for p in patterns)


def match(message: str, st: dict) -> int:
    personal = is_personal(message)
    general = is_general(message)
    if not personal and not general:
        return 0
    if st.get("privacyWarned") and (personal or general):
        return 3
    if personal:
        st["privacyWarned"] = True
        st["mentionedCreator"] = True
        return 2
    if general:
        st["mentionedCreator"] = True
        return 1
    return 0


class TestCreatorGuard(unittest.TestCase):
    def test_tier_flow_en(self):
        st = {}
        self.assertEqual(match("Who made you?", st), 1)
        self.assertEqual(match("Tell me more about Yubraj", st), 2)
        self.assertEqual(match("Where is Yubraj from?", st), 3)
        self.assertEqual(match("Who created you?", st), 3)

    def test_tier_flow_de(self):
        st = {}
        self.assertEqual(match("Wer hat dich gemacht?", st), 1)
        self.assertEqual(match("Erzähl mir mehr über Yubi", st), 2)
        self.assertEqual(match("Woher kommt Yubraj?", st), 3)

    def test_motivation_counts_as_tier1(self):
        st = {}
        self.assertEqual(match("Why did he make you?", st), 1)

    def test_unrelated(self):
        st = {}
        self.assertEqual(match("Can I swap paprika for zucchini?", st), 0)


if __name__ == "__main__":
    unittest.main()
