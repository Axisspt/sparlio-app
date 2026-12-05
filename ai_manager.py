"""
Sparlio AI provider manager — multi-key free-tier pool with failover + load balance.

Provider catalog is loaded from ai_config.json (Tech Radar) so models/endpoints
can be swapped without rewriting Python. Secrets stay in env vars only.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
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

COOLDOWN_SEC = 45.0
_CONFIG_PATH = Path(__file__).resolve().parent / "ai_config.json"
# Per-attempt HTTP timeout — fail over fast instead of hanging until the browser aborts
_AI_HTTP_TIMEOUT = httpx.Timeout(12.0, connect=5.0)
_SPEED_SLOT_ORDER = (
    "groq",
    "groq_2",
    "gemini_4",
    "cloudflare",
    "gemini_1",
    "gemini_2",
    "gemini_3",
    "openrouter_free",
    "openrouter_2",
    "cerebras",
    "github_models",
    "deepseek",
    "mistral",
    "xai",
)


@dataclass(frozen=True)
class ProviderSlot:
    """One configured (or empty) provider slot — secrets stay in env only."""

    slot_id: str
    env_name: str
    kind: str  # gemini | openai_compat | cloudflare
    label: str
    api_url: str = ""
    model: str = ""
    account_env: str = ""
    model_fallbacks: Tuple[str, ...] = ()
    tier: str = ""


_DEFAULT_SLOTS: Tuple[ProviderSlot, ...] = (
    ProviderSlot("gemini_1", "GEMINI_API_KEY", "gemini", "gemini", model="gemini-2.0-flash"),
    ProviderSlot("gemini_2", "GEMINI_API_KEY_2", "gemini", "gemini", model="gemini-2.0-flash"),
    ProviderSlot(
        "groq",
        "GROQ_API_KEY",
        "openai_compat",
        "groq",
        api_url="https://api.groq.com/openai/v1/chat/completions",
        model="llama-3.3-70b-versatile",
    ),
    ProviderSlot(
        "openrouter_free",
        "OPENROUTER_API_KEY",
        "openai_compat",
        "openrouter",
        api_url="https://openrouter.ai/api/v1/chat/completions",
        model="openrouter/free",
    ),
)

_DEFAULT_GEMINI_MODELS = (
    "gemini-2.0-flash",
    "gemini-2.5-flash",
    "gemini-flash-latest",
    "gemini-2.0-flash-lite",
    "gemini-1.5-flash",
)


def load_ai_config(path: Optional[Path] = None) -> Dict[str, Any]:
    cfg_path = path or _CONFIG_PATH
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return raw
    except Exception as exc:
        logger.warning("ai_config.json not loaded (%s) — using built-in defaults", exc)
    return {
        "cooldown_sec": COOLDOWN_SEC,
        "load_balance": "round_robin",
        "gemini_model_fallbacks": list(_DEFAULT_GEMINI_MODELS),
        "providers": [],
    }


def slots_from_config(cfg: Dict[str, Any]) -> Tuple[ProviderSlot, ...]:
    rows = cfg.get("providers") or []
    out: List[ProviderSlot] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        if row.get("enabled") is False:
            continue
        slot_id = str(row.get("id") or "").strip()
        env_name = str(row.get("env") or "").strip()
        kind = str(row.get("kind") or "openai_compat").strip()
        if not slot_id or not env_name:
            continue
        fallbacks_raw = row.get("model_fallbacks") or []
        fallbacks = tuple(str(x).strip() for x in fallbacks_raw if str(x).strip())
        out.append(
            ProviderSlot(
                slot_id=slot_id,
                env_name=env_name,
                kind=kind,
                label=str(row.get("label") or slot_id).strip(),
                api_url=str(row.get("api_url") or "").strip(),
                model=str(row.get("model") or "").strip(),
                account_env=str(row.get("account_env") or "").strip(),
                model_fallbacks=fallbacks,
                tier=str(row.get("tier") or "").strip(),
            )
        )
    return tuple(out) if out else _DEFAULT_SLOTS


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
        "neurons",
        "daily limit",
    )
    return any(n in blob for n in needles)


class AIManager:
    """
    Multi-provider chat with per-slot cooldown + round-robin across healthy keys.
    One provider attempt at a time — never parallel for the same request.
    """

    def __init__(self, cooldown_sec: float = COOLDOWN_SEC) -> None:
        self._cooldown_until: Dict[str, float] = {}
        self._success_counts: Dict[str, int] = {}
        self._fail_counts: Dict[str, int] = {}
        self._rr_lock = threading.Lock()
        self._rr_index = 0
        self.reload_config()
        if cooldown_sec != COOLDOWN_SEC:
            self.cooldown_sec = float(cooldown_sec)

    def reload_config(self) -> None:
        self.config = load_ai_config()
        self.slots: Tuple[ProviderSlot, ...] = slots_from_config(self.config)
        self.gemini_fallbacks: Tuple[str, ...] = tuple(
            str(x) for x in (self.config.get("gemini_model_fallbacks") or _DEFAULT_GEMINI_MODELS) if x
        ) or _DEFAULT_GEMINI_MODELS
        self.load_balance = str(self.config.get("load_balance") or "round_robin").strip().lower()
        try:
            self.cooldown_sec = float(self.config.get("cooldown_sec") or COOLDOWN_SEC)
        except (TypeError, ValueError):
            self.cooldown_sec = COOLDOWN_SEC
        logger.info(
            "AI Tech Radar loaded: %d provider slots, cooldown=%ss, balance=%s",
            len(self.slots),
            self.cooldown_sec,
            self.load_balance,
        )

    def slot_configured(self, slot: ProviderSlot) -> bool:
        if not _env_key(slot.env_name):
            return False
        if slot.kind == "cloudflare" and slot.account_env and not _env_key(slot.account_env):
            return False
        return True

    def configured_slots(self) -> Dict[str, bool]:
        return {s.slot_id: self.slot_configured(s) for s in self.slots}

    def any_configured(self) -> bool:
        return any(self.configured_slots().values())

    def gemini_configured(self) -> bool:
        return any(
            _env_key(n)
            for n in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3", "GEMINI_API_KEY_4")
        )

    def radar_summary(self) -> Dict[str, Any]:
        now = time.time()
        return {
            "config_version": self.config.get("version"),
            "cooldown_sec": self.cooldown_sec,
            "load_balance": self.load_balance,
            "gemini_model_fallbacks": list(self.gemini_fallbacks),
            "pool": {
                "configured": sum(1 for s in self.slots if self.slot_configured(s)),
                "total_slots": len(self.slots),
                "cooling": sum(
                    1
                    for s in self.slots
                    if self.slot_configured(s) and self._cooldown_until.get(s.slot_id, 0) > now
                ),
            },
            "providers": [
                {
                    "id": s.slot_id,
                    "kind": s.kind,
                    "label": s.label,
                    "model": s.model,
                    "api_url": s.api_url,
                    "env": s.env_name,
                    "tier": s.tier,
                    "configured": self.slot_configured(s),
                    "cooling": self.slot_configured(s)
                    and self._cooldown_until.get(s.slot_id, 0) > now,
                    "successes": self._success_counts.get(s.slot_id, 0),
                    "fails": self._fail_counts.get(s.slot_id, 0),
                }
                for s in self.slots
            ],
        }

    def provider_status(self) -> Dict[str, Any]:
        now = time.time()
        slots: Dict[str, Any] = {}
        for s in self.slots:
            configured = self.slot_configured(s)
            cooling = configured and self._cooldown_until.get(s.slot_id, 0) > now
            slots[s.slot_id] = configured
            if cooling:
                slots[f"{s.slot_id}_cooling"] = True
        return slots

    def _mark_cooldown(self, slot_id: str, reason: str) -> None:
        until = time.time() + self.cooldown_sec
        self._cooldown_until[slot_id] = until
        self._fail_counts[slot_id] = self._fail_counts.get(slot_id, 0) + 1
        logger.warning(
            "AI slot %s cooling down for %.0fs (%s)",
            slot_id,
            self.cooldown_sec,
            reason,
        )

    def _usable_slots(self, *, speed_first: bool = False) -> List[ProviderSlot]:
        now = time.time()
        out: List[ProviderSlot] = []
        for s in self.slots:
            if not self.slot_configured(s):
                continue
            if self._cooldown_until.get(s.slot_id, 0) > now:
                continue
            out.append(s)
        if not out:
            return out
        if speed_first:
            rank = {sid: i for i, sid in enumerate(_SPEED_SLOT_ORDER)}
            out.sort(key=lambda s: rank.get(s.slot_id, 100))
            return out
        if self.load_balance == "least_used":
            out.sort(key=lambda s: self._success_counts.get(s.slot_id, 0))
            return out
        # round_robin (default): rotate start index across healthy slots
        with self._rr_lock:
            start = self._rr_index % len(out)
            self._rr_index = (self._rr_index + 1) % max(1, len(out))
        return out[start:] + out[:start]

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
        for m in [preferred_model, env_model, *self.gemini_fallbacks]:
            if m and m not in models:
                models.append(m)

        last_status: Optional[int] = None
        last_detail = ""
        from services.http_pool import get_http_client

        client = get_http_client()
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
                            "temperature": 0.45,
                            "maxOutputTokens": 700,
                        },
                    },
                    timeout=_AI_HTTP_TIMEOUT,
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
        if "openrouter" in slot.slot_id or "openrouter.ai" in (slot.api_url or ""):
            headers["HTTP-Referer"] = (
                os.getenv("PUBLIC_BASE_URL")
                or "https://sparlio-app-1.onrender.com"
            ).rstrip("/")
            headers["X-Title"] = "Sparlio"

        models: List[str] = []
        for m in [slot.model, *slot.model_fallbacks]:
            if m and m not in models:
                models.append(m)
        if not models:
            return None, None, "no_model"

        last_status: Optional[int] = None
        last_detail = ""
        from services.http_pool import get_http_client

        client = get_http_client()
        for model in models:
            try:
                res = await client.post(
                    slot.api_url,
                    headers=headers,
                    json={
                        "model": model,
                        "messages": msgs,
                        "temperature": 0.45,
                        "max_tokens": 700,
                    },
                    timeout=_AI_HTTP_TIMEOUT,
                )
                last_status = res.status_code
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
                    last_detail = "empty_content"
                    continue
                last_detail = body[:240]
                if _is_rate_or_quota(res.status_code, body):
                    return None, res.status_code, last_detail
                if res.status_code in (404, 400):
                    continue
            except httpx.TimeoutException:
                return None, None, "timeout"
            except httpx.HTTPError as exc:
                return None, None, f"http:{exc}"
        return None, last_status, last_detail

    async def _call_cloudflare(
        self,
        slot: ProviderSlot,
        api_token: str,
        system: str,
        user_msg: str,
        turns: List[Dict[str, str]],
    ) -> Tuple[Optional[str], Optional[int], str]:
        account_id = _env_key(slot.account_env or "CLOUDFLARE_ACCOUNT_ID")
        if not account_id:
            return None, None, "missing_account_id"

        msgs: List[Dict[str, str]] = [{"role": "system", "content": system}]
        for turn in turns:
            msgs.append({"role": turn["role"], "content": turn["content"]})
        msgs.append({"role": "user", "content": user_msg})

        models: List[str] = []
        for m in [slot.model, *slot.model_fallbacks]:
            if m and m not in models:
                models.append(m)

        headers = {
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
        }
        last_status: Optional[int] = None
        last_detail = ""
        from services.http_pool import get_http_client

        client = get_http_client()
        for model in models:
            url = (
                f"https://api.cloudflare.com/client/v4/accounts/{account_id}"
                f"/ai/run/{model}"
            )
            try:
                res = await client.post(
                    url,
                    headers=headers,
                    json={"messages": msgs},
                    timeout=_AI_HTTP_TIMEOUT,
                )
                last_status = res.status_code
                body = res.text or ""
                if res.status_code == 200:
                    data = res.json()
                    # Workers AI shapes vary: result.response | result[0].response | result
                    result = data.get("result") if isinstance(data, dict) else None
                    text = ""
                    if isinstance(result, dict):
                        text = str(result.get("response") or result.get("text") or "")
                    elif isinstance(result, list) and result:
                        first = result[0]
                        if isinstance(first, dict):
                            text = str(first.get("response") or first.get("text") or "")
                        else:
                            text = str(first)
                    elif isinstance(result, str):
                        text = result
                    if text.strip():
                        return text.strip(), 200, ""
                    last_detail = "empty_cf_result"
                    continue
                last_detail = body[:240]
                if _is_rate_or_quota(res.status_code, body):
                    return None, res.status_code, last_detail
            except httpx.TimeoutException:
                return None, None, "timeout"
            except httpx.HTTPError as exc:
                return None, None, f"http:{exc}"
        return None, last_status, last_detail

    async def generate_reply(
        self,
        message: str,
        history: Optional[Sequence[Any]] = None,
        lang: str = "de",
        mode: str = "help",
        context: Optional[Dict[str, Any]] = None,
        speed_first: bool = False,
    ) -> Tuple[str, str]:
        lang_code = (lang or "de").strip().lower()[:2] or "de"
        user_msg = (message or "").strip()
        if not user_msg:
            if not self.any_configured():
                return unconfigured_ai_reply(lang_code), "unconfigured"
            return transient_ai_reply(lang_code), "error"

        if not self.any_configured():
            logger.error(
                "No AI provider keys configured — see docs/FREE_AI_POOL.md "
                "(GEMINI_API_KEY / GROQ_API_KEY / OPENROUTER_API_KEY / …)"
            )
            return unconfigured_ai_reply(lang_code), "unconfigured"

        system = build_system_instruction(lang_code, mode=mode, context=context)
        # Cap history for faster prompts on Render free tier
        turns = normalize_history(history)
        if speed_first and len(turns) > 6:
            turns = turns[-6:]
        slots = self._usable_slots(speed_first=speed_first or (mode or "").lower() == "recipe")
        # Hard cap attempts so we never cascade until the client times out
        max_attempts = 3 if speed_first or (mode or "").lower() == "recipe" else 5
        slots = slots[:max_attempts]
        if not slots:
            slots = [s for s in self.slots if self.slot_configured(s)][:max_attempts]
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
                elif slot.kind == "cloudflare":
                    text, status, detail = await self._call_cloudflare(
                        slot, api_key, system, user_msg, turns
                    )
                else:
                    text, status, detail = await self._call_openai_compat(
                        slot, api_key, system, user_msg, turns
                    )
            except Exception as exc:
                last_err = f"{slot.slot_id}:{exc}"
                self._fail_counts[slot.slot_id] = self._fail_counts.get(slot.slot_id, 0) + 1
                logger.warning("AI slot %s failed: %s", slot.slot_id, exc)
                continue

            if text:
                self._success_counts[slot.slot_id] = self._success_counts.get(slot.slot_id, 0) + 1
                try:
                    from services.edge_metrics import metrics

                    metrics.incr(f"ai_ok_{slot.label}")
                except Exception:
                    pass
                logger.info("AI reply via %s (%s)", slot.slot_id, slot.label)
                return self._apply_intelligence(text, mode), slot.label

            last_err = f"{slot.slot_id}:status={status}:detail={detail}"
            if status is None and detail == "timeout":
                logger.warning("AI slot %s timeout — trying next", slot.slot_id)
                continue
            if _is_rate_or_quota(status, detail or ""):
                self._mark_cooldown(slot.slot_id, f"http {status}")
                continue
            self._fail_counts[slot.slot_id] = self._fail_counts.get(slot.slot_id, 0) + 1
            logger.warning(
                "AI slot %s unsuccessful (status=%s) — trying next",
                slot.slot_id,
                status,
            )

        logger.error("All AI providers failed; last_err=%s", last_err)
        return transient_ai_reply(lang_code), "error"

    @staticmethod
    def _apply_intelligence(text: str, mode: str) -> str:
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


ai_manager = AIManager()


async def generate_reply(
    message: str,
    history: Optional[Sequence[Any]] = None,
    lang: str = "de",
    mode: str = "help",
    context: Optional[Dict[str, Any]] = None,
    speed_first: bool = False,
) -> Tuple[str, str]:
    return await ai_manager.generate_reply(
        message,
        history=history,
        lang=lang,
        mode=mode,
        context=context,
        speed_first=speed_first,
    )


def configured_slots() -> Dict[str, bool]:
    return ai_manager.configured_slots()


def any_provider_configured() -> bool:
    return ai_manager.any_configured()


def gemini_configured() -> bool:
    return ai_manager.gemini_configured()


def radar_summary() -> Dict[str, Any]:
    return ai_manager.radar_summary()


def reload_ai_config() -> Dict[str, Any]:
    ai_manager.reload_config()
    return ai_manager.radar_summary()
