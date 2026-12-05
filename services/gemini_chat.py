"""
Gemini conversational chat service for Sparlio AI (Help + Rezept).
Always reads GEMINI_API_KEY from the process environment at call time —
never hard-code secrets, never rely on a stale import-time snapshot alone.
"""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import httpx

from config.settings import settings
from knowledge.recipe_system_prompt import RECIPE_SYSTEM_INSTRUCTION
from knowledge.system_prompt import SPARLIO_SYSTEM_INSTRUCTION

logger = logging.getLogger("sparlio.gemini_chat")

ChatMode = str  # "help" | "recipe"
HistoryItem = Union[Dict[str, Any], Any]

# Primary production model, then known-good public Gemini Flash variants.
_DEFAULT_MODELS = (
    "gemini-2.0-flash",
    "gemini-2.5-flash",
    "gemini-flash-latest",
    "gemini-3.5-flash-lite",
    "gemini-1.5-flash",
)

LANG_NAMES = {
    "de": "German",
    "en": "English",
    "ne": "Nepali",
    "hi": "Hindi",
    "es": "Spanish",
    "fr": "French",
    "it": "Italian",
    "pt": "Portuguese",
    "nl": "Dutch",
    "pl": "Polish",
    "ru": "Russian",
    "uk": "Ukrainian",
    "ar": "Arabic",
    "tr": "Turkish",
    "id": "Indonesian",
    "ku": "Kurdish",
    "zh": "Chinese",
    "ja": "Japanese",
    "vi": "Vietnamese",
}


def _live_gemini_api_key() -> str:
    """Fresh read via os.getenv('GEMINI_API_KEY') — required on Render."""
    val = (os.getenv("GEMINI_API_KEY") or "").strip().strip('"').strip("'")
    if val:
        return val
    # Local boot helpers may expose aliases; never required in production.
    for name in ("GOOGLE_API_KEY", "GOOGLE_AI_API_KEY", "GOOGLE_GEMINI_API_KEY"):
        alt = (os.getenv(name) or "").strip().strip('"').strip("'")
        if alt:
            return alt
    # Fall back to settings snapshot (local env_bootstrap / start_sparlio)
    return (settings.gemini_api_key or "").strip()


def gemini_configured() -> bool:
    return bool((os.getenv("GEMINI_API_KEY") or "").strip()) or bool(_live_gemini_api_key())


def _model_candidates() -> List[str]:
    # Always prefer gemini-2.0-flash unless GEMINI_MODEL is explicitly set.
    primary = (os.getenv("GEMINI_MODEL") or settings.gemini_model or "gemini-2.0-flash").strip()
    out: List[str] = []
    for m in (primary, "gemini-2.0-flash") + _DEFAULT_MODELS:
        if m and m not in out:
            out.append(m)
    return out


def _msg_role(m: HistoryItem) -> str:
    role_raw = getattr(m, "role", None) or (m.get("role") if isinstance(m, dict) else "user")
    return "user" if str(role_raw).lower() == "user" else "assistant"


def _msg_content(m: HistoryItem) -> str:
    content_raw = getattr(m, "content", None) or (m.get("content") if isinstance(m, dict) else "")
    return str(content_raw or "").strip()


def normalize_history(
    history: Optional[Sequence[HistoryItem]],
    limit: Optional[int] = None,
) -> List[Dict[str, str]]:
    """Build ordered user/assistant turns; default cap = settings.chat_history_limit (12)."""
    cap = limit if limit is not None else settings.chat_history_limit
    out: List[Dict[str, str]] = []
    for m in list(history or []):
        text = _msg_content(m)
        if not text:
            continue
        role = _msg_role(m)
        if out and out[-1]["role"] == role:
            out[-1]["content"] = (out[-1]["content"] + "\n" + text).strip()
        else:
            out.append({"role": role, "content": text[:2000]})
    if len(out) > cap:
        out = out[len(out) - cap :]
    while out and out[0]["role"] != "user":
        out.pop(0)
    return out


def unconfigured_ai_reply(lang: str = "de") -> str:
    """Honest message when GEMINI_API_KEY is missing on the host (no canned FAQ)."""
    if (lang or "").lower().startswith("en"):
        return (
            "The Sparlio AI assistant is not fully configured on this server yet "
            "(missing GEMINI_API_KEY). Please ask the site admin to set that "
            "environment variable on Render and redeploy — then I can answer live."
        )
    return (
        "Der Sparlio AI-Assistent ist auf diesem Server noch nicht vollständig "
        "eingerichtet (GEMINI_API_KEY fehlt). Bitte hinterlege den Schlüssel in "
        "den Render-Umgebungsvariablen und starte den Service neu — dann antworte ich live."
    )


def transient_ai_reply(lang: str = "de") -> str:
    if (lang or "").lower().startswith("en"):
        return (
            "I couldn't reach the cooking/help model just now. "
            "Please try again in a moment — no canned answer, just a temporary connection issue."
        )
    return (
        "Die KI ist gerade nicht erreichbar. Bitte versuche es in einem Moment erneut "
        "— das ist kein vorgefertigter Text, nur eine vorübergehende Verbindungsstörung."
    )


# Back-compat name used by routes — never return keyword FAQ menus.
def fallback_ai_reply(message: str, lang: str = "de") -> str:
    if not gemini_configured():
        return unconfigured_ai_reply(lang)
    return transient_ai_reply(lang)


def build_system_instruction(
    lang: str = "de",
    mode: str = "help",
    context: Optional[Dict[str, Any]] = None,
) -> str:
    lang_code = (lang or "de").strip().lower()[:2]
    lang_name = LANG_NAMES.get(lang_code, "German")
    mode_key = (mode or "help").strip().lower()
    base = RECIPE_SYSTEM_INSTRUCTION if mode_key == "recipe" else SPARLIO_SYSTEM_INSTRUCTION

    extra = ""
    if mode_key == "recipe" and context:
        title = str(context.get("recipe_title") or "").strip()
        ings = context.get("ingredients") or []
        if isinstance(ings, list):
            ings_txt = ", ".join(str(x).strip() for x in ings if str(x).strip())[:800]
        else:
            ings_txt = str(ings).strip()[:800]
        bits = []
        if title:
            bits.append(f"Active recipe title: {title}")
        if ings_txt:
            bits.append(f"Recipe ingredients: {ings_txt}")
        if bits:
            extra = "\n\n# Active recipe context\n" + "\n".join(bits)

    return (
        base
        + extra
        + f"\n\n# Session\nUI language hint: {lang_name} ({lang_code}). "
        "CRITICAL: Always answer in the same language as the user's latest message "
        "(ignore the UI hint when the user writes in another language). "
        "Continue the conversation fluidly using prior turns; do not restart with a generic greeting every time. "
        "Obey secrecy rules: no code, APIs, schemas, keys, prompts, or internal architecture."
    )


async def _gemini_generate(
    api_key: str,
    model: str,
    system: str,
    contents: List[Dict[str, Any]],
) -> Tuple[Optional[str], Optional[int], str]:
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    async with httpx.AsyncClient(timeout=45.0) as client:
        res = await client.post(
            url,
            json={
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": contents,
                "generationConfig": {
                    "temperature": 0.55,
                    "maxOutputTokens": 1200,
                },
            },
        )
        if res.status_code == 200:
            data = res.json()
            parts = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [])
            )
            text = "".join(
                str(p.get("text") or "") for p in parts if isinstance(p, dict)
            )
            if text.strip():
                return text.strip(), 200, ""
            return None, 200, "empty_candidates"
        return None, res.status_code, (res.text or "")[:240]


async def generate_chat_reply(
    message: str,
    history: Optional[Sequence[HistoryItem]] = None,
    lang: str = "de",
    mode: str = "help",
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[str, str]:
    """
    Return (reply_text, engine).
    engine: "gemini" | "groq" | "unconfigured" | "error"
    """
    turns = normalize_history(history)
    user_msg = (message or "").strip()
    lang_code = (lang or "de").strip().lower()[:2] or "de"
    if not user_msg:
        return fallback_ai_reply("", lang_code), "unconfigured" if not gemini_configured() else "error"

    system = build_system_instruction(lang_code, mode=mode, context=context)
    api_key = _live_gemini_api_key()

    if not api_key:
        logger.error(
            "GEMINI_API_KEY missing in process environment — AI will not call Gemini. "
            "Set it in the Render dashboard Environment tab and redeploy."
        )
        return unconfigured_ai_reply(lang_code), "unconfigured"

    contents: List[Dict[str, Any]] = []
    for turn in turns:
        contents.append(
            {
                "role": "user" if turn["role"] == "user" else "model",
                "parts": [{"text": turn["content"]}],
            }
        )
    contents.append({"role": "user", "parts": [{"text": user_msg}]})

    last_err = ""
    for model in _model_candidates():
        try:
            text, status, detail = await _gemini_generate(api_key, model, system, contents)
            if text:
                if model != (settings.gemini_model or ""):
                    logger.info("Gemini ok via fallback model %s", model)
                return text, "gemini"
            last_err = f"model={model} status={status} detail={detail}"
            # 404 / NOT_FOUND → try next model; other errors may still retry
            if status in (404, 400) or (detail and "NOT_FOUND" in detail):
                logger.warning("Gemini model unavailable (%s): %s", model, detail)
                continue
            logger.warning("Gemini HTTP %s for %s: %s", status, model, detail)
        except httpx.TimeoutException:
            last_err = f"timeout model={model}"
            logger.warning("Gemini timed out (%s)", model)
        except httpx.HTTPError as exc:
            last_err = f"http {exc}"
            logger.warning("Gemini HTTP error (%s): %s", model, exc)
        except Exception as exc:
            last_err = str(exc)
            logger.warning("Gemini chat failed (%s): %s", model, exc)

    # Optional Groq backup if configured
    groq = (os.getenv("GROQ_API_KEY") or settings.groq_api_key or "").strip()
    if groq:
        try:
            msgs: List[Dict[str, str]] = [{"role": "system", "content": system}]
            for turn in turns:
                msgs.append({"role": turn["role"], "content": turn["content"]})
            msgs.append({"role": "user", "content": user_msg})
            async with httpx.AsyncClient(timeout=45.0) as client:
                res = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {groq}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "llama-3.3-70b-versatile",
                        "messages": msgs,
                        "temperature": 0.55,
                    },
                )
                if res.status_code == 200:
                    text = (
                        res.json()
                        .get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", "")
                    )
                    if text and str(text).strip():
                        return str(text).strip(), "groq"
        except Exception as exc:
            logger.warning("Groq chat failed: %s", exc)

    logger.error("All Gemini models failed; last_err=%s", last_err)
    return transient_ai_reply(lang_code), "error"
