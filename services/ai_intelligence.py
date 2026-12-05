"""
Sparlio AI intelligence layer — post-process model replies so Sparlio features
(shopping-list Add button, Hilfsdienst redirect, recipe formatting) stay reliable
even when a backup provider forgets the machine tokens.
"""
from __future__ import annotations

import re
from typing import List, Tuple

_ING_BLOCK_RE = re.compile(
    r"\[\[INGREDIENTS\]\]\s*([\s\S]*?)\s*\[\[/INGREDIENTS\]\]",
    re.IGNORECASE,
)
_OPEN_HELP_RE = re.compile(r"\[\[\s*OPEN_HILFSDIENST\s*\]\]", re.IGNORECASE)

_ING_HEADING_RE = re.compile(
    r"(?im)^(?:#{1,3}\s*)?(?:zutaten|ingredients|einkaufsliste|shopping list|what you(?:'|’)ll need|you need)\s*:?\s*$"
)
_STOP_HEADING_RE = re.compile(
    r"(?im)^(?:#{1,3}\s*)?(?:anleitung|zubereitung|steps|instructions|method|directions|"
    r"nährwerte|nutrition|tips|hinweise|notes)\b"
)
_BULLET_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+(.+)$")


def extract_ingredients_block(text: str) -> Tuple[str, List[str]]:
    """Strip [[INGREDIENTS]]…[[/INGREDIENTS]] and return (clean_reply, names)."""
    raw = text or ""
    found: List[str] = []
    match = _ING_BLOCK_RE.search(raw)
    if match:
        body = match.group(1) or ""
        for line in body.splitlines():
            name = _clean_ing_line(line)
            if name and name.lower() not in {x.lower() for x in found}:
                found.append(name)
        clean = _ING_BLOCK_RE.sub("", raw).strip()
        return clean, found
    return raw, found


def _clean_ing_line(line: str) -> str:
    name = (line or "").strip().lstrip("-*•").strip()
    name = re.sub(r"^\d+[.)]\s*", "", name).strip()
    if not name or len(name) > 120:
        return ""
    if re.match(
        r"^(zutaten|ingredients|einkaufsliste|shopping list|anleitung|steps|instructions)\b",
        name,
        re.I,
    ):
        return ""
    return name


def heuristic_ingredients_from_reply(text: str) -> List[str]:
    """
    Recover a shopping list when the model forgot the [[INGREDIENTS]] block.
    Looks for bullet/numbered lines under a Zutaten/Ingredients heading,
    or a dense bullet cluster (3+ items).
    """
    raw = text or ""
    if not raw.strip():
        return []
    # Prefer explicit block if present
    _, blocked = extract_ingredients_block(raw)
    if blocked:
        return blocked

    lines = raw.splitlines()
    out: List[str] = []
    seen = set()
    in_section = False
    loose_bullets: List[str] = []

    def push(name: str) -> None:
        cleaned = _clean_ing_line(name)
        if not cleaned:
            return
        key = cleaned.lower()
        if key in seen:
            return
        seen.add(key)
        out.append(cleaned)

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if in_section and out:
                break
            continue
        if _ING_HEADING_RE.match(stripped):
            in_section = True
            continue
        if in_section and _STOP_HEADING_RE.match(stripped):
            break
        bullet = _BULLET_RE.match(stripped)
        if bullet:
            item = bullet.group(1)
            if in_section:
                push(item)
            else:
                loose_bullets.append(item)
        elif in_section and len(stripped) < 80 and not re.search(r"[.!?]$", stripped):
            push(stripped)

    if not out and len(loose_bullets) >= 3:
        for item in loose_bullets:
            push(item)
    return out


def ensure_ingredients_block(reply: str, mode: str = "help") -> Tuple[str, List[str]]:
    """
    For recipe mode: guarantee a parseable ingredient list for the Add-to-list button.
    Returns (display_reply_without_block, ingredients).
    """
    text = reply or ""
    clean, ings = extract_ingredients_block(text)
    if ings:
        return clean, ings
    if (mode or "").strip().lower() != "recipe":
        return clean, []
    recovered = heuristic_ingredients_from_reply(clean)
    return clean, recovered


def detect_hilfsdienst_redirect(reply: str) -> Tuple[str, bool]:
    """Remove [[OPEN_HILFSDIENST]] token; return (clean_text, should_redirect)."""
    text = reply or ""
    if not _OPEN_HELP_RE.search(text):
        return text, False
    clean = _OPEN_HELP_RE.sub("", text).strip()
    clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
    return clean, True


def polish_reply(reply: str, mode: str = "help") -> dict:
    """
    Full post-process pass used by ai_manager after a provider returns text.
    """
    text = (reply or "").strip()
    text, redirect = detect_hilfsdienst_redirect(text)
    display, ingredients = ensure_ingredients_block(text, mode=mode)
    display = re.sub(r"\n{3,}", "\n\n", display).strip()
    return {
        "reply": display,
        "list_ingredients": ingredients,
        "redirect_hilfsdienst": redirect,
    }
