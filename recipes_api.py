import os
import json
import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from typing import List, Optional

from services.chat_guard import enforce_chat_rate_limit

router = APIRouter(prefix="/api/recipes", tags=["recipes"])

class RecipeSearchRequest(BaseModel):
    query: str = Field(..., max_length=200)
    servings: int = Field(2, ge=1, le=24)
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
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={api_key}"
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
            res = await client.get(f"https://www.themealdb.com/api/json/v1/1/search.php?s={query}")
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
async def search_recipes(req: RecipeSearchRequest, request: Request):
    enforce_chat_rate_limit(request, bucket="recipes")
    q = req.query.strip()[:200]
    lang = "en" if req.lang == "en" else "de"
    if not q:
        return {"recipes": [], "engine": "none"}
    recipes = await fetch_gemini(q, req.servings, lang)
    if not recipes:
        recipes = await fetch_groq(q, req.servings, lang)
    if not recipes:
        recipes = await fetch_fallback(q, lang)
    suffix = "recipe" if lang == "en" else "Rezept"
    from urllib.parse import quote_plus
    return {
        "recipes": recipes,
        "engine": recipes[0]["source"] if recipes else "none",
        "google_url": f"https://www.google.com/search?q={quote_plus(q + ' ' + suffix)}",
        "servings": req.servings,
    }


class ChatTurn(BaseModel):
    role: str = "user"  # user | assistant
    content: str = ""


class StoreContext(BaseModel):
    store_name: str = ""
    in_stock: List[str] = []
    out_of_stock: List[str] = []
    nearby_tips: List[str] = []  # e.g. "Zucchini · Rewe (0.4 km)"


class SubstituteRequest(BaseModel):
    message: str = Field(..., max_length=4000)
    recipe_title: str = Field("", max_length=200)
    ingredients: List[str] = Field(default_factory=list)
    lang: str = "de"
    history: List[ChatTurn] = Field(default_factory=list)
    store: Optional[StoreContext] = None



def _annotate_store_stock(suggestions: List[dict], store: Optional[StoreContext], lang: str) -> List[dict]:
    if not store:
        return suggestions
    in_stock = {s.lower() for s in (store.in_stock or [])}
    out_stock = {s.lower() for s in (store.out_of_stock or [])}
    store_name = store.store_name or ("your store" if lang == "en" else "deinem Markt")
    annotated = []
    for s in suggestions:
        name = str(s.get("name") or "").strip()
        reason = str(s.get("reason") or "").strip()
        key = name.lower()
        stock = "unknown"
        if any(key in x or x in key for x in in_stock if x):
            stock = "in"
            if lang == "en":
                reason = (reason + " " if reason else "") + f"Likely available at {store_name}."
            else:
                reason = (reason + " " if reason else "") + f"Vermutlich verfügbar bei {store_name}."
        elif any(key in x or x in key for x in out_stock if x):
            stock = "out"
            if lang == "en":
                reason = (reason + " " if reason else "") + f"May be missing at {store_name} — check a nearby market."
            else:
                reason = (reason + " " if reason else "") + f"Könnte bei {store_name} fehlen — prüfe einen Markt in der Nähe."
        annotated.append({"name": name, "reason": reason.strip(), "stock": stock})
    # Prefer in-stock suggestions first.
    annotated.sort(key=lambda x: 0 if x.get("stock") == "in" else (2 if x.get("stock") == "out" else 1))
    return annotated


def _fallback_substitutions(message: str, lang: str, store: Optional[StoreContext] = None) -> dict:
    """No hardcoded paprika/zucchini catalogs — chats use /api/chat (Gemini)."""
    if lang == "en":
        reply = (
            "The cooking assistant is temporarily unavailable. "
            "Please open Rezept AI on Start (✨ AI-Chat) — it talks to Gemini directly."
        )
    else:
        reply = (
            "Die Rezept-KI ist gerade nicht erreichbar. "
            "Bitte nutze die Rezept AI auf Start (✨ AI-Chat) — sie spricht direkt mit Gemini."
        )
    return {"reply": reply, "suggestions": [], "engine": "fallback"}


def _format_history(history: List[ChatTurn], limit: int = 8) -> str:
    lines = []
    for turn in (history or [])[-limit:]:
        role = (turn.role or "user").strip().lower()
        label = "User" if role == "user" else "Assistant"
        content = (turn.content or "").strip()
        if content:
            lines.append(f"{label}: {content}")
    return "\n".join(lines) if lines else "(no prior messages)"


def build_substitute_prompt(req: SubstituteRequest) -> str:
    ings = ", ".join(req.ingredients[:16]) if req.ingredients else "(none)"
    history_block = _format_history(req.history or [])
    store = req.store
    if store and (store.store_name or store.in_stock or store.out_of_stock):
        store_block = (
            f"Active store: {store.store_name or 'unknown'}\n"
            f"Likely in stock there: {', '.join(store.in_stock[:20]) or '(unknown)'}\n"
            f"Likely missing there: {', '.join(store.out_of_stock[:20]) or '(unknown)'}\n"
            f"Nearby market tips: {', '.join(store.nearby_tips[:6]) or '(none)'}\n"
        )
    else:
        store_block = "Active store: (not set)\n"
    if req.lang == "en":
        return (
            f"You are a friendly cooking chat assistant for the recipe \"{req.recipe_title or 'this dish'}\".\n"
            f"Recipe ingredients: {ings}\n"
            f"{store_block}"
            f"Recent chat:\n{history_block}\n"
            f"Latest user message: {req.message}\n"
            f"Reply in a warm, conversational tone (1-3 short sentences), as if texting a helpful cook friend.\n"
            f"IMPORTANT: Prefer substitutes that are likely in stock at the active store. Mention the store by name when useful.\n"
            f"If something is missing at that store, suggest a nearby tip when provided.\n"
            f"Reply ONLY as valid JSON:\n"
            f'{{"reply":"conversational answer","suggestions":[{{"name":"substitute item","reason":"1 short sentence","stock":"in|out|unknown"}}]}}\n'
            f"Give 0-4 suggestions (empty array if none). No markdown."
        )
    return (
        f"Du bist ein freundlicher Koch-Chat-Assistent für das Rezept „{req.recipe_title or 'dieses Gericht'}“.\n"
        f"Rezeptzutaten: {ings}\n"
        f"{store_block}"
        f"Bisheriger Chat:\n{history_block}\n"
        f"Aktuelle Nutzer-Nachricht: {req.message}\n"
        f"Antworte warm und gesprächig (1–3 kurze Sätze), wie ein hilfreicher Koch-Freund per Chat.\n"
        f"WICHTIG: Bevorzuge Ersatzzutaten, die im aktiven Markt eher verfügbar sind. Nenne den Markt, wenn sinnvoll.\n"
        f"Wenn etwas dort fehlt, nutze ggf. die Nearby-Tipps.\n"
        f"Antworte NUR als gültiges JSON:\n"
        f'{{"reply":"gesprächige Antwort","suggestions":[{{"name":"Ersatzzutat","reason":"1 kurzer Satz","stock":"in|out|unknown"}}]}}\n'
        f"Gib 0–4 Vorschläge (leeres Array wenn keine). Kein Markdown."
    )


async def fetch_substitute_gemini(req: SubstituteRequest) -> Optional[dict]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": build_substitute_prompt(req)}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.35},
    }
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            res = await client.post(url, json=payload)
            if res.status_code != 200:
                return None
            raw = res.json()["candidates"][0]["content"]["parts"][0]["text"]
            data = json.loads(raw)
            data["engine"] = "Gemini AI"
            return data
    except Exception:
        return None


async def fetch_substitute_groq(req: SubstituteRequest) -> Optional[dict]:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        return None
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": build_substitute_prompt(req)}],
        "temperature": 0.35,
    }
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            res = await client.post(url, headers=headers, json=payload)
            if res.status_code != 200:
                return None
            raw = res.json()["choices"][0]["message"]["content"].strip()
            if raw.startswith("`"):
                raw = raw.strip("`").replace("json", "", 1).strip()
            data = json.loads(raw)
            data["engine"] = "Groq AI"
            return data
    except Exception:
        return None


@router.post("/substitute")
async def substitute_ingredient(req: SubstituteRequest, request: Request):
    enforce_chat_rate_limit(request, bucket="recipes")
    lang = "en" if req.lang == "en" else "de"
    msg = (req.message or "").strip()
    if not msg:
        empty = "What would you like to swap?" if lang == "en" else "Was möchtest du ersetzen?"
        return {"reply": empty, "suggestions": [], "engine": "none"}
    history = []
    for turn in (req.history or [])[-8:]:
        role = (turn.role or "user").strip().lower()
        if role not in ("user", "assistant"):
            role = "user"
        content = (turn.content or "").strip()
        if content:
            history.append(ChatTurn(role=role, content=content))
    store = req.store
    normalized = SubstituteRequest(
        message=msg,
        recipe_title=req.recipe_title or "",
        ingredients=req.ingredients or [],
        lang=lang,
        history=history,
        store=store,
    )
    data = await fetch_substitute_gemini(normalized)
    if not data:
        data = await fetch_substitute_groq(normalized)
    if not data:
        data = _fallback_substitutions(msg, lang, store)
    suggestions = []
    for s in (data.get("suggestions") or [])[:4]:
        if isinstance(s, dict) and s.get("name"):
            suggestions.append({
                "name": str(s.get("name")).strip(),
                "reason": str(s.get("reason") or "").strip(),
                "stock": str(s.get("stock") or "unknown").strip().lower(),
            })
    if store and suggestions and not any(s.get("stock") in ("in", "out") for s in suggestions):
        suggestions = _annotate_store_stock(suggestions, store, lang)
    return {
        "reply": str(data.get("reply") or "").strip(),
        "suggestions": suggestions,
        "engine": data.get("engine") or "Catalog",
        "store_name": (store.store_name if store else "") or "",
    }
