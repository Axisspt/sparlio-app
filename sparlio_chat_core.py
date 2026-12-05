"""
Backward-compatible re-exports for older imports.
Prefer: services.gemini_chat + knowledge.system_prompt + config.settings
"""
from knowledge.system_prompt import (
    SPARLIO_SUPPORT_KNOWLEDGE,
    SPARLIO_SYSTEM_INSTRUCTION,
)
from services.gemini_chat import (
    build_system_instruction,
    fallback_ai_reply,
    gemini_configured,
    generate_chat_reply,
    normalize_history,
)

__all__ = [
    "SPARLIO_SYSTEM_INSTRUCTION",
    "SPARLIO_SUPPORT_KNOWLEDGE",
    "build_system_instruction",
    "fallback_ai_reply",
    "gemini_configured",
    "generate_chat_reply",
    "normalize_history",
]
