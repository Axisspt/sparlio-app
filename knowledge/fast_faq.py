"""
Instant Hilfsdienst answers (DE/EN) — no network. Keep short and UI-accurate.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

# (intent_id, keywords, de, en)
FAQ: List[Tuple[str, Tuple[str, ...], str, str]] = [
    (
        "greeting",
        ("hallo", "hi ", "hey", "guten tag", "servus", "moin", "hello", "good morning", "good evening"),
        "Hi! Ich bin der Sparlio AI Hilfsdienst. Frag mich z. B. nach Liste, Märkte, Bestellen, Konto oder Standort — ich führe dich kurz durch die App.",
        "Hi! I'm Sparlio AI Hilfsdienst. Ask about Lists, Markets, Checkout, Account, or Location — I'll guide you through the app.",
    ),
    (
        "einleitung",
        ("einleitung", "was ist sparlio", "what is sparlio", "über sparlio", "about sparlio", "wie funktioniert sparlio", "how does sparlio work", "overview", "überblick", "start guide"),
        "Sparlio hilft beim Einkaufen: Liste bauen → Märkte vergleichen → bestellen. Unten: Start, Liste, Märkte, Bestellen, Konto. Standort oben setzen, dann Vorschläge in der Nähe.",
        "Sparlio helps you shop: build a list → compare markets → checkout. Bottom nav: Start, List, Markets, Order, Account. Set your location in the header for nearby stores.",
    ),
    (
        "liste",
        ("liste", "einkaufsliste", "shopping list", "artikel hinzufügen", "add item", "jetzt bestellen", "list chip"),
        "Liste: unten „Liste“ öffnen → Artikel mit + hinzufügen → abhaken. „Jetzt bestellen“ startet den Checkout. Mehrere Listen als Chips wechseln. Nach Login synchronisiert Sparlio die Listen im Konto.",
        "List: open „Liste“ → add items with + → tick them off. „Order now“ starts checkout. Switch lists via chips. After login, lists sync to your account.",
    ),
    (
        "maerkte",
        ("märkte", "maerkte", "markt", "markets", "läden", "stores", "vergleich", "compare", "ki-berater", "berater"),
        "Märkte: unten „Märkte“ → Sparlio sortiert Läden nach Verfügbarkeit/Entfernung. Radius wählen, Laden öffnen, Route nutzen. Optional Sparlio KI-Berater für Aufteilung.",
        "Markets: open „Märkte“ → stores ranked by availability/distance. Adjust radius, open a shop sheet, use Route. Optional Sparlio KI-Berater can split the basket.",
    ),
    (
        "bestellen",
        ("bestellen", "checkout", "zahlung", "payment", "tan", "abholung", "lieferung", "pay"),
        "Bestellen: aus der Liste „Jetzt bestellen“ oder Tab „Bestellen“. Abholung/Lieferung wählen, Zahlen, Sicherheitscode (TAN) aus der E-Mail eingeben. Keine Kartendaten speichert Sparlio selbst.",
        "Checkout: from the list tap „Order now“ or open „Bestellen“. Choose pickup/delivery, pay, enter the email security code (TAN). Sparlio itself doesn't store raw card numbers.",
    ),
    (
        "konto",
        ("konto", "login", "anmelden", "registr", "signup", "passwort", "account", "profil"),
        "Konto: unten „Konto“ → registrieren/anmelden. Nach Bestätigung per E-Mail-Code bist du eingeloggt. Adresse unter Profil speichern. Passwort vergessen? „Passwort vergessen“ auf Konto.",
        "Account: open „Konto“ → sign up / log in. Confirm with the email code. Save your address in profile. Forgot password? Use „Forgot password“ on Account.",
    ),
    (
        "standort",
        ("standort", "location", "adresse", "wo bin ich", "gps", "📍"),
        "Standort: oben „Standort wählen“ tippen → Adresse suchen oder erlauben. Dann zeigt Sparlio Märkte und Wege in deiner Nähe.",
        "Location: tap „Choose location“ in the header → search an address or allow GPS. Then Sparlio shows nearby markets and routes.",
    ),
    (
        "rezept_ai_redirect",
        ("rezept", "kochen", "rezept ai", "zutaten", "ersatz", "recipe", "cooking", "substitute"),
        "Für Rezepte & Zutaten-Ersatz: Start → „Rezept & Zutaten-Tausch“ → ✨ AI-Chat. Ich helfe hier bei der App — Rezept AI kocht mit dir.",
        "For recipes & swaps: Start → „Rezept & Zutaten-Tausch“ → ✨ AI-Chat. I help with the app here — Rezept AI cooks with you.",
    ),
    (
        "hilfe",
        ("hilfe", "help", "kontakt", "support", "faq", "problem"),
        "Hilfe: oben „Hilfe“ oder /help.html — dort findest du FAQ, Kontaktformular, Bewertung und diesen Hilfsdienst-Chat.",
        "Help: open „Hilfe“ in the header or /help.html — FAQ, contact form, rating, and this Hilfsdienst chat live there.",
    ),
    (
        "sprache",
        ("sprache", "language", "englisch", "deutsch", "🌐"),
        "Sprache: oben auf 🌐 tippen und deine Sprache wählen. Die App-Oberfläche und dieser Chat folgen dann der Wahl.",
        "Language: tap 🌐 in the header and pick your language. The UI and this chat follow that choice.",
    ),
]


def match_faq(message: str, lang: str = "de") -> Optional[Dict[str, str]]:
    text = " " + (message or "").strip().lower() + " "
    if len(text.strip()) < 2:
        return None
    en = (lang or "de").lower().startswith("en")
    # Prefer longer / more specific keyword hits
    best = None
    best_score = 0
    for intent, keys, de, eng in FAQ:
        score = 0
        for k in keys:
            if k in text:
                score += max(1, len(k) // 3)
        if score > best_score:
            best_score = score
            best = (intent, eng if en else de)
    if not best or best_score < 1:
        return None
    # Avoid hijacking long free-form questions that only mention a weak keyword
    if best_score < 2 and len((message or "").split()) > 14:
        return None
    return {"intent": best[0], "reply": best[1], "engine": "fast_faq"}
