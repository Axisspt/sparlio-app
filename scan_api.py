import os
import json
import re
import base64
import httpx
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Form, Request

from services.client_ip import client_ip
from services.rate_limit import public_write_limiter

router = APIRouter(prefix="/api/scan", tags=["scan"])

_MAX_SCAN_BYTES = int(os.getenv("SPARLIO_MAX_UPLOAD_BYTES") or str(6_291_456))

_ENV_LOADED = False


def _load_dotenv_once():
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    _ENV_LOADED = True
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


def _extract_json_array(text: str):
    text = (text or "").strip()
    if not text:
        return []
    try:
        data = json.loads(text)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("items", "products", "names", "list"):
                if isinstance(data.get(key), list):
                    return data[key]
    except Exception:
        pass
    match = re.search(r"\[[\s\S]*\]", text)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, list):
                return data
        except Exception:
            return []
    return []


def _normalize_items(raw_items, lang: str):
    cleaned = []
    seen = set()
    for it in raw_items or []:
        if isinstance(it, str):
            name = it.strip()
            price = 1.49
        elif isinstance(it, dict):
            name = str(it.get("name") or it.get("item") or it.get("title") or "").strip()
            try:
                price = round(float(it.get("price") or 1.49), 2)
            except Exception:
                price = 1.49
        else:
            continue
        name = re.sub(r"\s+", " ", name).strip(" -•\t")
        if len(name) < 2:
            continue
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append({"name": name, "price": price})
    return cleaned


@router.post("/image")
async def scan_image(
    request: Request,
    file: UploadFile = File(...),
    lang: str = Form("de"),
):
    _load_dotenv_once()
    allowed, retry_after = public_write_limiter.allow("scan:" + client_ip(request))
    if not allowed:
        return {
            "ok": False,
            "engine": "rate_limited",
            "items": [],
            "error": f"Too many scans. Retry in {retry_after}s.",
        }
    try:
        raw_bytes = await file.read()
    except Exception:
        return {"ok": False, "engine": "error", "items": [], "error": "Could not read uploaded image."}

    if not raw_bytes:
        return {"ok": False, "engine": "error", "items": [], "error": "Empty image upload."}
    if len(raw_bytes) > _MAX_SCAN_BYTES:
        return {
            "ok": False,
            "engine": "error",
            "items": [],
            "error": f"Image too large (max {_MAX_SCAN_BYTES} bytes).",
        }

    mime = file.content_type or "image/jpeg"
    if not str(mime).startswith("image/"):
        mime = "image/jpeg"
    b64 = base64.b64encode(raw_bytes).decode("utf-8")

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return {
            "ok": False,
            "engine": "client_ocr",
            "items": [],
            "error": "GEMINI_API_KEY missing. Falling back to client OCR."
        }

    lang_hint = "German and English" if lang != "en" else "English and German"
    prompt = (
        f"You are extracting a grocery shopping list from a photo (handwritten list, typed list, "
        f"screenshot, product package, or supermarket receipt). Language context: {lang_hint}.\n"
        "Return ONLY a JSON array of grocery/food/household shopping item names.\n"
        "Rules:\n"
        "- Include only real shopping items (food, drinks, household/cleaning, drugstore basics).\n"
        "- Prefer clean product names (German grocery names OK), no prices, no quantities unless part of the name.\n"
        "- Ignore store headers, addresses, dates, totals, payment info, barcodes, and ads.\n"
        "- Deduplicate similar lines.\n"
        '- Output format example: ["Vollmilch 1L","Spaghetti 500g","Spülmittel"]\n'
        "If nothing readable, return []."
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={api_key}"
    payload = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": mime, "data": b64}}
            ]
        }],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.1
        }
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.post(url, json=payload)
        if res.status_code != 200:
            detail = ""
            try:
                detail = res.json().get("error", {}).get("message") or res.text[:200]
            except Exception:
                detail = res.text[:200]
            return {
                "ok": False,
                "engine": "gemini_error",
                "items": [],
                "error": f"Gemini API failed ({res.status_code}): {detail or 'unknown error'}"
            }

        body = res.json()
        txt = (
            body.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
        )
        raw_items = _extract_json_array(txt)
        cleaned = _normalize_items(raw_items, lang)
        if not cleaned:
            return {
                "ok": False,
                "engine": "Gemini Vision AI",
                "items": [],
                "error": "Image could not be read into grocery items."
            }
        return {"ok": True, "engine": "Gemini Vision AI", "items": cleaned, "error": None}
    except Exception as exc:
        return {
            "ok": False,
            "engine": "gemini_error",
            "items": [],
            "error": f"Scan failed: {type(exc).__name__}"
        }
