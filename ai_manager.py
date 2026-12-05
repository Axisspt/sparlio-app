"""
Sparlio AI provider manager — sequential failover across multiple API keys.

Used by /api/chat so routes stay thin. Never logs or returns secret values.
Configured via Render / process environment variables only.
"""
from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import httpx

from services.ai_intelligence import ensure_ingredients_block
from services.gemini_chat import (
    build_system_instruction,
    normalize_history,
    transient_ai_reply,
    unconfigured_ai_reply,
)

logger = logging.getLogger("sparlio.ai_manager")

COOLDOWN_SEC = 60.0


@dataclass(frozen=True)
class ProviderSlot:
    """One configured (or empty) provider slot — secrets stay in env only."""

    slot_id: str  # e.g. gemini_1 — safe for /health
    env_name: str
    kind: str  # gemini | openai_compat
    label: str  # engine label returned to clients
    # openai-compatible endpoint + model (ignored for gemini)
    api_url: str = ""
    model: str = ""


# Order = failover order. Blank env vars are skipped automatically.
PROVIDER_SLOTS: Tuple[ProviderSlot, ...] = (
    ProviderSlot(
        slot_id="gemini_1",
        env_name="GEMINI_API_KEY",
        kind="gemini",
        label="gemini",
        model="gemini-2.0-flash",
    ),
    ProviderSlot(
        slot_id="gemini_2",
        env_name="GEMINI_API_KEY_2",
        kind="gemini",
        label="gemini",
        model="gemini-2.0-flash",
    ),
    ProviderSlot(
        slot_id="groq",
        env_name="GROQ_API_KEY",
        kind="openai_compat",
        label="groq",
        api_url="https://api.groq.com/openai/v1/chat/completions",
        model="llama-3.3-70b-versatile",
    ),
    ProviderSlot(
        slot_id="openrouter",
        env_name="OPENROUTER_API_KEY",
        kind="openai_compat",
        label="openrouter",
        api_url="https://openrouter.ai/api/v1/chat/completions",
        model="google/gemini-2.0-flash-001",
    ),
    ProviderSlot(
        slot_id="mistral",
        env_name="MISTRAL_API_KEY",
        kind="openai_compat",
        label="mistral",
        api_url="https://api.mistral.ai/v1/chat/completions",
        model="mistral-small-latest",
    ),
    ProviderSlot(
        slot_id="xai",
        env_name="XAI_API_KEY",
        kind="openai_compat",
        label="xai",
        api_url="https://api.x.ai/v1/chat/completions",
        model="grok-2-latest",
    ),
)

_GEMINI_MODELS = (
    "gemini-2.0-flash",
    "gemini-2.5-flash",
    "gemini-flash-latest",
    "gemini-3.5-flash-lite",
    "gemini-1.5-flash",
)


def _env_key(name: str) -> str:
    return (os.getenv(name) or "").strip().strip('"').strip("'")


def _is_rate_or_quota(status: Optional[int], body: str = "") -> bool:
    if status == 429:
        return True
    blob = (body or "").lower()
    needles = (
        "rate limit",
        "rate_limit",
        "quota",
        "resource_exhausted",
        "too many requests",
        "exceeded",
        "insufficient_quota",
    )
    return any(n in blob for n in needles)


class AIManager:
    """
    Sequential multi-provider chat with per-slot cooldown after 429/quota.
    One provider attempt at a time — never parallel for the same request.
    """

    def __init__(self, cooldown_sec: float = COOLDOWN_SEC) -> None:
        self.cooldown_sec = float(cooldown_sec)
        # slot_id -> unix timestamp until which the slot is cooling down
        self._cooldown_until: Dict[str, float] = {}

    # --- config / health (never expose secrets) ---

    def slot_configured(self, slot: ProviderSlot) -> bool:
        return bool(_env_key(slot.env_name))

    def configured_slots(self) -> Dict[str, bool]:
        return {s.slot_id: self.slot_configured(s) for s in PROVIDER_SLOTS}

    def any_configured(self) -> bool:
        return any(self.configured_slots().values())

    def gemini_configured(self) -> bool:
        return bool(_env_key("GEMINI_API_KEY") or _env_key("GEMINI_API_KEY_2"))

    def provider_status(self) -> Dict[str, Any]:
        """Safe summary for /health — booleans only, plus cooldown flags."""
        now = time.time()
        slots = {}
        for s in PROVIDER_SLOTS:
            configured = self.slot_configured(s)
            cooling = configured and self._cooldown_until.get(s.slot_id, 0) > now
            slots[s.slot_id] = configured
            if cooling:
                slots[f"{s.slot_id}_cooling"] = True
        return slots

    def _mark_cooldown(self, slot_id: str, reason: str) -> None:
        until = time.time() + self.cooldown_sec
        self._cooldown_until[slot_id] = until
        logger.warning(
            "AI slot %s cooling down for %.0fs (%s)",
            slot_id,
            self.cooldown_sec,
            reason,
        )

    def _usable_slots(self) -> List[ProviderSlot]:
        now = time.time()
        out: List[ProviderSlot] = []
        for s in PROVIDER_SLOTS:
            if not self.slot_configured(s):
                continue
            if self._cooldown_until.get(s.slot_id, 0) > now:
                continue
            out.append(s)
        return out

    # --- providers ---

    async def _call_gemini(
        self,
        api_key: str,
        system: str,
        user_msg: str,
        turns: List[Dict[str, str]],
        preferred_model: str,
    ) -> Tuple[Optional[str], Optional[int], str]:
        contents: List[Dict[str, Any]] = []
        for turn in turns:
            contents.append(
                {
                    "role": "user" if turn["role"] == "user" else "model",
                    "parts": [{"text": turn["content"]}],
                }
            )
        contents.append({"role": "user", "parts": [{"text": user_msg}]})

        models: List[str] = []
        env_model = (os.getenv("GEMINI_MODEL") or "").strip()
        for m in [preferred_model, env_model, *_GEMINI_MODELS]:
            if m and m not in models:
                models.append(m)

        last_status: Optional[int] = None
        last_detail = ""
        async with httpx.AsyncClient(timeout=45.0) as client:
            for model in models:
                url = (
                    "https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model}:generateContent?key={api_key}"
                )
                try:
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
                    last_status = res.status_code
                    body = res.text or ""
                    if res.status_code == 200:
                        data = res.json()
                        parts = (
                            data.get("candidates", [{}])[0]
                            .get("content", {})
                            .get("parts", [])
                        )
                        text = "".join(
                            str(p.get("text") or "")
                            for p in parts
                            if isinstance(p, dict)
                        )
                        if text.strip():
                            return text.strip(), 200, ""
                        last_detail = "empty_candidates"
                        continue
                    last_detail = body[:240]
                    if _is_rate_or_quota(res.status_code, body):
                        return None, res.status_code, last_detail
                    if res.status_code in (404, 400) and "NOT_FOUND" in body:
                        continue
                    # Non-retryable for this key? still allow next model; other errors → next provider
                    if res.status_code >= 500:
                        return None, res.status_code, last_detail
                except httpx.TimeoutException:
                    return None, None, "timeout"
                except httpx.HTTPError as exc:
                    return None, None, f"http:{exc}"
        return None, last_status, last_detail

    async def _call_openai_compat(
        self,
        slot: ProviderSlot,
        api_key: str,
        system: str,
        user_msg: str,
        turns: List[Dict[str, str]],
    ) -> Tuple[Optional[str], Optional[int], str]:
        msgs: List[Dict[str, str]] = [{"role": "system", "content": system}]
        for turn in turns:
            msgs.append({"role": turn["role"], "content": turn["content"]})
        msgs.append({"role": "user", "content": user_msg})

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        # OpenRouter recommends these optional headers
        if slot.slot_id == "openrouter":
            headers["HTTP-Referer"] = (
                os.getenv("PUBLIC_BASE_URL")
                or "https://sparlio-app-1.onrender.com"
            ).rstrip("/")
            headers["X-Title"] = "Sparlio"

        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                res = await client.post(
                    slot.api_url,
                    headers=headers,
                    json={
                        "model": slot.model,
                        "messages": msgs,
                        "temperature": 0.55,
                    },
                )
                body = res.text or ""
                if res.status_code == 200:
                    text = (
                        res.json()
                        .get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", "")
                    )
                    if text and str(text).strip():
                        return str(text).strip(), 200, ""
                    return None, 200, "empty_content"
                return None, res.status_code, body[:240]
        except httpx.TimeoutException:
            return None, None, "timeout"
        except httpx.HTTPError as exc:
            return None, None, f"http:{exc}"

    # --- public API ---

    async def generate_reply(
        self,
        message: str,
        history: Optional[Sequence[Any]] = None,
        lang: str = "de",
        mode: str = "help",
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[str, str]:
        """
        Generate one assistant reply with sequential provider failover.
        Returns (reply_text, engine_label).
        """
        lang_code = (lang or "de").strip().lower()[:2] or "de"
        user_msg = (message or "").strip()
        if not user_msg:
            if not self.any_configured():
                return unconfigured_ai_reply(lang_code), "unconfigured"
            return transient_ai_reply(lang_code), "error"

        if not self.any_configured():
            logger.error(
                "No AI provider keys configured "
                "(GEMINI_API_KEY / GEMINI_API_KEY_2 / GROQ_API_KEY / …)"
            )
            return unconfigured_ai_reply(lang_code), "unconfigured"

        system = build_system_instruction(lang_code, mode=mode, context=context)
        turns = normalize_history(history)
        slots = self._usable_slots()
        if not slots:
            # All configured keys are in cooldown — try again ignoring cooldown as last resort
            slots = [s for s in PROVIDER_SLOTS if self.slot_configured(s)]
            logger.warning("All AI slots cooling down; forcing sequential retry of configured slots")

        last_err = ""
        for slot in slots:
            api_key = _env_key(slot.env_name)
            if not api_key:
                continue
            try:
                if slot.kind == "gemini":
                    text, status, detail = await self._call_gemini(
                        api_key,
                        system,
                        user_msg,
                        turns,
                        preferred_model=slot.model or "gemini-2.0-flash",
                    )
                else:
                    text, status, detail = await self._call_openai_compat(
                        slot, api_key, system, user_msg, turns
                    )
            except Exception as exc:
                last_err = f"{slot.slot_id}:{exc}"
                logger.warning("AI slot %s failed: %s", slot.slot_id, exc)
                continue

            if text:
                logger.info("AI reply via %s (%s)", slot.slot_id, slot.label)
                return self._apply_intelligence(text, mode), slot.label

            last_err = f"{slot.slot_id}:status={status}:detail={detail}"
            if status is None and detail == "timeout":
                logger.warning("AI slot %s timeout — trying next", slot.slot_id)
                continue
            if _is_rate_or_quota(status, detail or ""):
                self._mark_cooldown(slot.slot_id, f"http {status}")
                continue
            logger.warning(
                "AI slot %s unsuccessful (status=%s) — trying next",
                slot.slot_id,
                status,
            )

        logger.error("All AI providers failed; last_err=%s", last_err)
        return transient_ai_reply(lang_code), "error"

    @staticmethod
    def _apply_intelligence(text: str, mode: str) -> str:
        """
        Restore Sparlio recipe/shopping intelligence if a backup model omitted tokens.
        Keeps [[INGREDIENTS]] in the reply so /api/chat + frontend Add-to-list still work.
        """
        display, ings = ensure_ingredients_block(text, mode=mode)
        if (mode or "").strip().lower() == "recipe" and ings and "[[INGREDIENTS]]" not in (text or ""):
            block = "\n".join(ings)
            return (
                display.rstrip()
                + "\n\n[[INGREDIENTS]]\n"
                + block
                + "\n[[/INGREDIENTS]]"
            )
        return text



# Process-wide singleton used by routes
ai_manager = AIManager()


async def generate_reply(
    message: str,
    history: Optional[Sequence[Any]] = None,
    lang: str = "de",
    mode: str = "help",
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[str, str]:
    """Module-level helper — routes call this."""
    return await ai_manager.generate_reply(
        message, history=history, lang=lang, mode=mode, context=context
    )


def configured_slots() -> Dict[str, bool]:
    return ai_manager.configured_slots()


def any_provider_configured() -> bool:
    return ai_manager.any_configured()


def gemini_configured() -> bool:
    return ai_manager.gemini_configured()
