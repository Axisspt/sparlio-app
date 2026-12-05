"""
Probe configured AI pool slots (no secrets printed).
Usage: python scripts/probe_ai_pool.py
"""
from __future__ import annotations

import asyncio
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import env_bootstrap  # noqa: F401
import ai_manager


async def main() -> None:
    radar = ai_manager.radar_summary()
    print("AI pool version:", radar.get("config_version"))
    print("Load balance:", radar.get("load_balance"))
    print("Pool:", radar.get("pool"))
    print("--- providers ---")
    for p in radar.get("providers") or []:
        flag = "ON " if p.get("configured") else "off"
        print(
            f"  [{flag}] {p.get('id'):18} tier={p.get('tier') or '-':12} "
            f"model={p.get('model')}"
        )

    configured = [p for p in (radar.get("providers") or []) if p.get("configured")]
    if not configured:
        print("\nNo keys set. Add free keys in Render env — see docs/FREE_AI_POOL.md")
        return

    print("\nSmoke generate_reply (help mode)…")
    reply, engine = await ai_manager.generate_reply(
        "Say hi in one short sentence.",
        history=[],
        lang="en",
        mode="help",
    )
    print("engine:", engine)
    print("reply:", (reply or "")[:180])


if __name__ == "__main__":
    asyncio.run(main())
