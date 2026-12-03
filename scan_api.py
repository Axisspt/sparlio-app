import os
import json
import base64
import httpx
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional

router = APIRouter(prefix="/api/scan", tags=["scan"])

@router.post("/image")
async def scan_image(file: UploadFile = File(...), lang: str = Form("de")):
    raw_bytes = await file.read()
    mime = file.content_type or "image/jpeg"
    b64 = base64.b64encode(raw_bytes).decode("utf-8")

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key:
        prompt = (
            "Read this shopping list, receipt, or grocery product photo. "
            "Extract every grocery/household item you see. "
            "Return ONLY a valid JSON array of objects with 'name' (string) and 'price' (number in EUR, estimate realistic German supermarket price if missing). "
            'Example: [{"name":"Vollmilch 1L","price":1.15},{"name":"Spaghetti 500g","price":1.29}]'
        )
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        payload = {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime, "data": b64}}
                ]
            }],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}
        }
        try:
            async with httpx.AsyncClient(timeout=18.0) as client:
                res = await client.post(url, json=payload)
                if res.status_code == 200:
                    txt = res.json()["candidates"][0]["content"]["parts"][0]["text"]
                    items = json.loads(txt)
                    cleaned = []
                    for it in items:
                        name = str(it.get("name", "")).strip()
                        if name:
                            cleaned.append({
                                "name": name,
                                "price": round(float(it.get("price") or 1.49), 2)
                            })
                    if cleaned:
                        return {"engine": "Gemini Vision AI", "items": cleaned}
        except Exception:
            pass

    # Fallback signal so browser Tesseract OCR extracts text when no API key is configured
    return {"engine": "client_ocr", "items": []}
