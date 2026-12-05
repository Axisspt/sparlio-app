"""
Instant Rezept-AI replies for greetings, capability, and a few staple dishes.
Includes [[INGREDIENTS]] so Add-to-list still works.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

CAPABILITY_DE = (
    "Ich bin Sparlio Rezept AI — Rezepte, Zutaten-Ersatz, Portionen und Einkaufslisten. "
    "Schreib z. B. „Pasta für 2“, „Ersatz für Sahne“ oder häng ein Foto an. "
    "App-Hilfe (Liste/Märkte)? Dann öffne den Sparlio AI Hilfsdienst.\n[[OPEN_HILFSDIENST]]"
)
CAPABILITY_EN = (
    "I'm Sparlio Rezept AI — recipes, swaps, portions, and shopping lists. "
    "Try “pasta for 2”, “swap for cream”, or attach a photo. "
    "App help (lists/markets)? Open Sparlio AI Hilfsdienst.\n[[OPEN_HILFSDIENST]]"
)

GREET_DE = (
    "Hallo! Sag mir ein Gericht, eine Zutat zum Ersetzen oder häng ein Essensfoto an — "
    "ich antworte kurz und praxisnah. App-Fragen → Hilfsdienst.\n[[OPEN_HILFSDIENST]]"
)
GREET_EN = (
    "Hi! Tell me a dish, an ingredient to swap, or attach a food photo — "
    "I'll keep it practical. App questions → Hilfsdienst.\n[[OPEN_HILFSDIENST]]"
)

# dish_key -> (keywords, de_body, en_body, ingredients)
STAPLES: List[Tuple[str, Tuple[str, ...], str, str, List[str]]] = [
    (
        "pasta_aglio",
        ("aglio", "aglio e olio", "spaghetti öl", "knoblauch pasta", "garlic pasta"),
        "Spaghetti Aglio e Olio (2 Portionen)\n1) 200g Spaghetti al dente kochen.\n"
        "2) 3 Knoblauchzehen in Olivenöl goldgelb, Chili dazu.\n"
        "3) Nudeln schwenken, Petersilie, Salz, Parmesan.\nFertig in ~15 Min.",
        "Spaghetti Aglio e Olio (2 servings)\n1) Boil 200g spaghetti al dente.\n"
        "2) Gently fry 3 garlic cloves in olive oil, add chili.\n"
        "3) Toss pasta with parsley, salt, Parmesan.\nReady in ~15 min.",
        ["Spaghetti 200g", "Knoblauch", "Olivenöl", "Chiliflocken", "Petersilie", "Parmesan"],
    ),
    (
        "omelette",
        ("omelett", "omelette", "rührei", "scrambled", "ei gericht"),
        "Schnelles Omelett (1 Portion)\n1) 2–3 Eier verquirlen, Salz/Pfeffer.\n"
        "2) Butter/Öl in der Pfanne, Eier stocken lassen.\n"
        "3) Belag nach Wahl (Käse, Tomate, Kräuter), zusammenklappen.\n~8 Min.",
        "Quick omelette (1 serving)\n1) Whisk 2–3 eggs, salt/pepper.\n"
        "2) Melt butter/oil, set the eggs gently.\n"
        "3) Add cheese/tomato/herbs, fold.\n~8 min.",
        ["Eier", "Butter oder Öl", "Salz", "Pfeffer", "Käse optional", "Tomate optional"],
    ),
    (
        "dal_bhat",
        ("dal bhat", "dalbhat", "dal", "linsenreis", "nepali"),
        "Einfacher Dal Bhat (2 Portionen)\n1) Reis waschen, garen.\n"
        "2) Rote Linsen mit Kurkuma, Salz, Wasser weich kochen.\n"
        "3) Temper: Zwiebel, Knoblauch, Kreuzkümmel in Öl, unterheben.\nMit Gemüse/Achar servieren.",
        "Simple Dal Bhat (2 servings)\n1) Rinse and cook rice.\n"
        "2) Simmer red lentils with turmeric, salt, water until soft.\n"
        "3) Temper onion, garlic, cumin in oil; stir in.\nServe with veg/achar.",
        ["Reis", "Rote Linsen", "Kurkuma", "Zwiebel", "Knoblauch", "Kreuzkümmel", "Öl", "Salz"],
    ),
    (
        "salad",
        ("salat", "salad", "gurkensalat", "tomato salad"),
        "Bunter Schnellsalat\n1) Tomate, Gurke, Zwiebel würfeln.\n"
        "2) Öl, Essig/Zitrone, Salz, Pfeffer.\n3) Kräuter obenauf. Frisch servieren.",
        "Quick mixed salad\n1) Dice tomato, cucumber, onion.\n"
        "2) Dress with oil, vinegar/lemon, salt, pepper.\n3) Add herbs. Serve fresh.",
        ["Tomate", "Gurke", "Zwiebel", "Olivenöl", "Essig oder Zitrone", "Salz", "Pfeffer"],
    ),
    (
        "tomato_soup",
        ("tomatensuppe", "tomato soup", "tomaten suppe"),
        "Tomatensuppe (2 Portionen)\n1) Zwiebel anbraten, Tomaten/Passata dazu.\n"
        "2) Mit Brühe 10 Min köcheln, pürieren.\n3) Salz, Pfeffer, optional Sahne/Basilikum.",
        "Tomato soup (2 servings)\n1) Sauté onion, add tomatoes/passata.\n"
        "2) Simmer with stock 10 min, blend.\n3) Season; optional cream/basil.",
        ["Zwiebel", "Passierte Tomaten", "Gemüsebrühe", "Olivenöl", "Salz", "Pfeffer", "Basilikum optional"],
    ),
]


def _pack(body: str, ings: List[str]) -> str:
    block = "\n".join(ings)
    return f"{body}\n\n[[INGREDIENTS]]\n{block}\n[[/INGREDIENTS]]"


def match_recipe_fast(
    message: str,
    lang: str = "de",
    context: Optional[Dict] = None,
) -> Optional[Dict[str, str]]:
    raw = (message or "").strip()
    text = raw.lower()
    if not text:
        return None
    en = (lang or "de").lower().startswith("en")

    # App-help diversion (fast redirect)
    app_needles = (
        "liste sync",
        "märkte",
        "maerkte",
        "bestellen",
        "checkout",
        "login",
        "konto",
        "passwort",
        "zahlung",
        "how do i use",
        "wie nutze ich",
        "app hilfe",
        "hilfsdienst",
    )
    if any(n in text for n in app_needles) and not any(
        n in text for n in ("rezept", "kochen", "recipe", "zutaten", "ersatz", "cook")
    ):
        return {
            "intent": "app_redirect",
            "reply": CAPABILITY_DE if not en else CAPABILITY_EN,
            "engine": "fast_recipe",
        }

    greet = (
        "hallo",
        "hi",
        "hey",
        "hello",
        "guten",
        "moin",
        "servus",
        "good morning",
    )
    if len(text.split()) <= 4 and any(g == text or text.startswith(g + " ") or text.endswith(" " + g) for g in greet):
        return {
            "intent": "greeting",
            "reply": GREET_EN if en else GREET_DE,
            "engine": "fast_recipe",
        }

    help_me = (
        "was kannst du",
        "what can you",
        "hilfe",
        "help",
        "capabilities",
        "was machst du",
    )
    if any(h in text for h in help_me):
        return {
            "intent": "capability",
            "reply": CAPABILITY_EN if en else CAPABILITY_DE,
            "engine": "fast_recipe",
        }

    # Staple recipes — only when the message looks like a cook request
    cookish = any(
        w in text
        for w in (
            "rezept",
            "recipe",
            "kochen",
            "cook",
            "mach",
            "make",
            "zubereiten",
            "idee",
            "für 1",
            "für 2",
            "portion",
        )
    ) or len(text.split()) <= 6
    if cookish:
        for _key, keys, de, eng, ings in STAPLES:
            if any(k in text for k in keys):
                body = eng if en else de
                # Scale hint from context servings if present
                title = ""
                if context and context.get("recipe_title"):
                    title = str(context.get("recipe_title"))
                if title and title.lower() not in body.lower():
                    body = f"{title}\n\n{body}"
                return {
                    "intent": "staple",
                    "reply": _pack(body, ings),
                    "engine": "fast_recipe",
                }

    # Ultra-simple swap: "ersatz für X" / "substitute for X"
    for prefix in ("ersatz für ", "ersatz fuer ", "substitute for ", "swap for ", "statt "):
        if prefix in text:
            item = text.split(prefix, 1)[-1].strip(" ?.!,")[:60]
            if item:
                if en:
                    reply = (
                        f"Quick swap for {item}: try a similar pantry item "
                        f"(same role: creamy → yogurt/oat cream; crunchy → cucumber/pepper; "
                        f"umami → tomato paste/soy). Tell me the dish for a tighter match."
                    )
                else:
                    reply = (
                        f"Schneller Ersatz für {item}: nimm etwas mit ähnlicher Rolle "
                        f"(cremig → Joghurt/Hafercreme; knackig → Gurke/Paprika; "
                        f"umami → Tomatenmark/Sojasauce). Sag mir das Gericht für einen treffsicheren Tausch."
                    )
                return {"intent": "swap", "reply": reply, "engine": "fast_recipe"}

    return None
