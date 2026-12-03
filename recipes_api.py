import os
import json
import httpx
from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter(prefix="/api/recipes", tags=["recipes"])

class RecipeSearchRequest(BaseModel):
    query: str
    servings: int = 2
    lang: str = "de"

STRICT_CATALOG = {
    "pasta": {
        "de": [
            {
                "title": "Spaghetti Aglio e Olio",
                "summary": "Klassische italienische Pasta mit Knoblauch, Olivenöl, Chili und Petersilie.",
                "prep_time": "15 Min.",
                "estimated_cost": "3,40 €",
                "ingredients": ["Spaghetti 500g", "Knoblauch", "Olivenöl", "Chiliflocken", "Petersilie", "Parmesan"],
                "source": "Katalog"
            },
            {
                "title": "Penne Arrabbiata",
                "summary": "Würzige Tomaten-Chili-Sauce auf al dente gekochten Penne-Nudeln.",
                "prep_time": "20 Min.",
                "estimated_cost": "4,10 €",
                "ingredients": ["Penne 500g", "Passierte Tomaten", "Knoblauch", "Chili", "Olivenöl", "Basilikum"],
                "source": "Katalog"
            },
            {
                "title": "Cremige Champignon-Sahne-Pasta",
                "summary": "Tagliatelle in herzhafter Pilz-Rahmsauce mit Zwiebeln und Kräutern.",
                "prep_time": "25 Min.",
                "estimated_cost": "5,20 €",
                "ingredients": ["Tagliatelle", "Champignons 250g", "Kochsahne", "Zwiebel", "Knoblauch", "Petersilie"],
                "source": "Katalog"
            }
        ],
        "en": [
            {
                "title": "Spaghetti Aglio e Olio",
                "summary": "Classic Italian pasta tossed with garlic, olive oil, chili flakes, and parsley.",
                "prep_time": "15 min",
                "estimated_cost": "3.40 €",
                "ingredients": ["Spaghetti 500g", "Garlic", "Olive oil", "Chili flakes", "Parsley", "Parmesan"],
                "source": "Catalog"
            },
            {
                "title": "Penne Arrabbiata",
                "summary": "Spicy tomato and chili sauce over al dente penne pasta.",
                "prep_time": "20 min",
                "estimated_cost": "4.10 €",
                "ingredients": ["Penne 500g", "Crushed tomatoes", "Garlic", "Chili", "Olive oil", "Basil"],
                "source": "Catalog"
            },
            {
                "title": "Creamy Mushroom Pasta",
                "summary": "Tagliatelle in a rich mushroom cream sauce with onions and herbs.",
                "prep_time": "25 min",
                "estimated_cost": "5.20 €",
                "ingredients": ["Tagliatelle", "Mushrooms 250g", "Cooking cream", "Onion", "Garlic", "Parsley"],
                "source": "Catalog"
            }
        ]
    }
}

def build_prompt(query: str, servings: int, lang: str) -> str:
    if lang == "en":
        return (
            f"You are a cooking and grocery assistant. The user is searching recipes for: '{query}' ({servings} servings).\n"
            f"STRICT RULE: Return ONLY dishes that directly match '{query}' (e.g. for 'pasta', ONLY noodle/pasta dishes, NEVER rice or potatoes).\n"
            f"Each of the 3 recipes must be clearly distinct with a short 1-sentence summary in English.\n"
            f"Reply ONLY as a valid JSON array with 3 objects:\n"
            f'[{{"title":"...","summary":"...","prep_time":"20 min","estimated_cost":"4.50 €","ingredients":["Ingredient 1","Ingredient 2"]}}]'
        )
    return (
        f"Du bist ein deutscher Koch- und Einkaufsassistent. Der Nutzer sucht Rezepte für: '{query}' ({servings} Portionen).\n"
        f"STRENGE REGEL: Gib AUSSCHLIESSLICH Gerichte zurück, die direkt zu '{query}' passen (z.B. bei 'Pasta' NUR Nudelgerichte, NIEMALS Reis oder Kartoffeln).\n"
        f"Jedes der 3 Rezepte muss sich klar voneinander unterscheiden und eine kurze 1-Satz-Beschreibung auf Deutsch haben.\n"
        f"Antworte NUR als gültiges JSON-Array mit exakt 3 Objekten:\n"
        f'[{{"title":"...","summary":"...","prep_time":"20 Min.","estimated_cost":"4,50 €","ingredients":["Zutat 1","Zutat 2"]}}]'
    )

async def fetch_gemini(query: str, servings: int, lang: str) -> Optional[List[dict]]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": build_prompt(query, servings, lang)}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4}
    }
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            res = await client.post(url, json=payload)
            if res.status_code != 200:
                return None
            raw = res.json()["candidates"][0]["content"]["parts"][0]["text"]
            items = json.loads(raw)
            for it in items:
                it["source"] = "Gemini AI"
            return items[:3]
    except Exception:
        return None

async def fetch_groq(query: str, servings: int, lang: str) -> Optional[List[dict]]:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        return None
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": build_prompt(query, servings, lang)}],
        "temperature": 0.4
    }
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            res = await client.post(url, headers=headers, json=payload)
            if res.status_code != 200:
                return None
            raw = res.json()["choices"][0]["message"]["content"].strip()
            if raw.startswith("`"):
                raw = raw.strip("").replace("json", "", 1).strip()
            items = json.loads(raw)
            for it in items:
                it["source"] = "Groq AI"
            return items[:3]
    except Exception:
        return None

async def fetch_fallback(query: str, lang: str) -> List[dict]:
    q = query.lower().strip()
    for key, localized in STRICT_CATALOG.items():
        if key in q or q in key:
            return localized.get(lang, localized["de"])
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            res = await client.get(f"[https://www.themealdb.com/api/json/v1/1/search.php?s=](https://www.themealdb.com/api/json/v1/1/search.php?s=){query}")
            meals = res.json().get("meals") or []
            results = []
            for m in meals[:3]:
                ings = [m.get(f"strIngredient{i}") for i in range(1, 9) if m.get(f"strIngredient{i}")]
                results.append({
                    "title": m["strMeal"],
                    "summary": f"{m.get('strCategory', 'Dish')} ({m.get('strArea', 'International')}) – matching '{query}'.",
                    "prep_time": "25 min" if lang == "en" else "25 Min.",
                    "estimated_cost": "5.00 €" if lang == "en" else "5,00 €",
                    "ingredients": ings,
                    "source": "Recipe DB" if lang == "en" else "Rezept-DB"
                })
            if results:
                return results
    except Exception:
        pass
    if lang == "en":
        return [{
            "title": f"{query.title()} – Homemade",
            "summary": f"Quick basic recipe specifically for {query.title()} with fresh ingredients.",
            "prep_time": "20 min",
            "estimated_cost": "4.50 €",
            "ingredients": [query.title(), "Olive oil", "Onion", "Garlic", "Salt & pepper"],
            "source": "Base Catalog"
        }]
    return [{
        "title": f"{query.title()} – Hausgemacht",
        "summary": f"Schnelles Grundrezept speziell für {query.title()} mit frischen Zutaten.",
        "prep_time": "20 Min.",
        "estimated_cost": "4,50 €",
        "ingredients": [query.title(), "Olivenöl", "Zwiebel", "Knoblauch", "Salz & Pfeffer"],
        "source": "Basis-Katalog"
    }]

@router.post("/search")
async def search_recipes(req: RecipeSearchRequest):
    q = req.query.strip()
    lang = "en" if req.lang == "en" else "de"
    if not q:
        return {"recipes": [], "engine": "none"}
    recipes = await fetch_gemini(q, req.servings, lang)
    if not recipes:
        recipes = await fetch_groq(q, req.servings, lang)
    if not recipes:
        recipes = await fetch_fallback(q, lang)
    suffix = "recipe" if lang == "en" else "Rezept"
    return {
        "recipes": recipes,
        "engine": recipes[0]["source"] if recipes else "none",
        "google_url": f"[https://www.google.com/search?q=](https://www.google.com/search?q=){q}+{suffix}"
    }
