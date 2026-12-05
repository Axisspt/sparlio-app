"""Normalize item units for price comparison (kg / l / stk)."""
from __future__ import annotations

import re
import unicodedata
from typing import Optional, Tuple

# Keyword → unit. First match wins.
_UNIT_RULES = [
    (r"\b(milch|hafermilch|joghurt|sahne|saft|wasser|ol|öl|essig|wein)\b", "l"),
    (r"\b(kaffee|mehl|zucker|reis|nudeln|spaghetti|pasta|kartoffel|zwiebel|apfel|banane|tomate|hackfleisch|hähnchen|hahnchen|lachs|käse|kase)\b", "kg"),
    (r"\b(butter|eier|brot|brötchen|brotchen|pizza|shampoo|toilettenpapier)\b", "stk"),
    (r"\b(milk|cream|juice|water|oil|yoghurt|yogurt)\b", "l"),
    (r"\b(coffee|flour|sugar|rice|pasta|potato|onion|apple|banana|tomato|minced|chicken|lamb|cheese|butter)\b", "kg"),
    (r"\b(egg|eggs|bread|pita|naan|pizza)\b", "stk"),
]

_EXPLICIT = re.compile(
    r"(?:per|/)\s*(kg|l|liter|litre|stk|stück|stueck|pcs?|piece)s?\b|"
    r"\b(\d+(?:[.,]\d+)?)\s*(kg|g|l|ml|stk|stück)\b",
    re.I,
)


def normalize_key(name: str) -> str:
    s = unicodedata.normalize("NFD", str(name or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = (
        s.replace("ä", "a")
        .replace("ö", "o")
        .replace("ü", "u")
        .replace("ß", "ss")
    )
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def detect_unit(item: str, hint: Optional[str] = None) -> Optional[str]:
    """
    Return 'kg' | 'l' | 'stk', or None if unit cannot be determined / compared.
    Explicit hints override keyword detection.
    """
    if hint:
        u = _canon_unit(hint)
        if u:
            return u
    key = normalize_key(item)
    if not key:
        return None
    m = _EXPLICIT.search(key)
    if m:
        raw = m.group(1) or m.group(3)
        return _canon_unit(raw)
    for pattern, unit in _UNIT_RULES:
        if re.search(pattern, key):
            return unit
    # Unknown staples default to piece so discounters still compare
    if len(key) >= 3:
        return "stk"
    return None


def _canon_unit(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    s = str(raw).lower().strip()
    if s in ("kg", "g", "kilogram", "kilo"):
        return "kg"
    if s in ("l", "liter", "litre", "ml"):
        return "l"
    if s in ("stk", "stück", "stueck", "pc", "pcs", "piece", "pieces"):
        return "stk"
    return None


def units_comparable(a: Optional[str], b: Optional[str]) -> bool:
    if not a or not b:
        return False
    return a == b


def parse_item_spec(raw: str) -> Tuple[str, Optional[str]]:
    """'Milch|l' or 'Milch' → (name, unit_hint)."""
    parts = str(raw or "").split("|", 1)
    name = parts[0].strip()
    hint = parts[1].strip() if len(parts) > 1 else None
    return name, hint
