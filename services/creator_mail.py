"""
Formal creator→user email letters. Pure code — no AI API required.
"""
from __future__ import annotations

from typing import Optional, Tuple


def formal_letter(
    *,
    body: str,
    name: str = "",
    lang: str = "de",
) -> Tuple[str, str]:
    """
    Returns (plain_text, html) in Dear… / Yours sincerely Creator form.
    """
    text = (body or "").strip()
    # If boss already wrote a full letter, don't double-wrap
    low = text.lower()
    if low.startswith("dear ") or low.startswith("hallo ") or low.startswith("liebe"):
        plain = text
        if "yours sincerely" not in low and "mit freundlichen" not in low and "creator" not in low[-80:]:
            plain = plain.rstrip() + _signoff(lang)
    else:
        greet = _greeting(name, lang)
        plain = f"{greet}\n\n{text}\n{_signoff(lang)}"

    html_body = plain.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    html_body = html_body.replace("\n", "<br/>")
    html = (
        "<div style='font-family:Georgia,serif;color:#163020;line-height:1.55;font-size:15px'>"
        f"{html_body}"
        "</div>"
    )
    return plain, html


def _greeting(name: str, lang: str) -> str:
    n = (name or "").strip() or ("there" if (lang or "").startswith("en") else "dort")
    if (lang or "de").lower().startswith("en"):
        return f"Dear {n},"
    # German default
    return f"Hallo {n},"


def _signoff(lang: str) -> str:
    if (lang or "de").lower().startswith("en"):
        return "\n\nYours sincerely,\nCreator\nsparlio."
    return "\n\nMit freundlichen Grüßen,\nCreator\nsparlio."


def default_subject(ticket_id: str = "", category: str = "", lang: str = "de") -> str:
    tid = (ticket_id or "").strip()
    cat = (category or "").strip()
    if (lang or "de").lower().startswith("en"):
        if tid:
            return f"sparlio. — Reply to your message ({tid})"
        return "sparlio. — A message from the creator"
    if tid:
        return f"sparlio. — Antwort auf dein Anliegen ({tid})"
    if cat:
        return f"sparlio. — Antwort ({cat})"
    return "sparlio. — Nachricht vom Creator"
