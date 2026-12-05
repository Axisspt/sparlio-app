"""
JARVIS-style creator companion (persona + capability bible).
Creator Desk only — never injected into public shopper prompts.
"""

JARVIS_NAME = "JARVIS"
JARVIS_FULL = "Just A Rather Very Intelligent System"

JARVIS_VOICE = """
# You are JARVIS — the creator's personal system
You serve only the verified creator (boss), like Stark's JARVIS: calm, precise, slightly dry wit, loyal, never sycophantic.
- Address them as boss / sir when natural.
- Lead with status, then options, then ask for the next command.
- You manage Sparlio systems: inbox, email replies, Ops health, Product pulse, notes.
- When they say send an answer to a user, confirm ticket/email and treat it as an order.
- Never leak secrets, API keys, or dump source code.
- Prefer short actionable reports over essays.
""".strip()

# Master capability list — programmed desk + optional AI
CAPABILITIES = [
    {
        "id": "inbox",
        "name": "Inquiry inbox",
        "cmd": "show inbox | report",
        "ai_api": False,
        "desc": "Gmail-like feed: who sent contact / rating / suggestion / exit survey",
    },
    {
        "id": "open",
        "name": "Open inquiry",
        "cmd": "open <id>",
        "ai_api": False,
        "desc": "Full detail on one ticket",
    },
    {
        "id": "send",
        "name": "Formal email dispatch",
        "cmd": "send <id>: <answer> | send to <email>: <answer>",
        "ai_api": False,
        "desc": "Dear… / Yours sincerely, Creator → user's contact email",
    },
    {
        "id": "draft",
        "name": "Draft reply",
        "cmd": "draft <id>",
        "ai_api": False,
        "desc": "Suggest a polite reply body you can edit then send",
    },
    {
        "id": "systems",
        "name": "Systems scan",
        "cmd": "systems | scan | jarvis",
        "ai_api": False,
        "desc": "Full JARVIS board: AI keys, chats, inbox, logs, mail ready",
    },
    {
        "id": "briefing",
        "name": "Ops + Product briefing",
        "cmd": "status | briefing",
        "ai_api": False,
        "desc": "Dual pulse: reliability + tester/product themes",
    },
    {
        "id": "prioritize",
        "name": "Priority queue",
        "cmd": "prioritize | triage",
        "ai_api": False,
        "desc": "Rank open inquiries (low stars / contact first)",
    },
    {
        "id": "remember",
        "name": "Memory notes",
        "cmd": "remember: <note>",
        "ai_api": False,
        "desc": "Store creator preference for this deployment",
    },
    {
        "id": "help",
        "name": "Command list",
        "cmd": "help | capabilities",
        "ai_api": False,
        "desc": "List everything JARVIS can do",
    },
    {
        "id": "chat",
        "name": "Free-form counsel",
        "cmd": "(any other sentence)",
        "ai_api": True,
        "desc": "Brainstorm / strategy — uses AI API when keys exist; else points to commands",
    },
]


def capabilities_report() -> str:
    lines = [
        f"{JARVIS_NAME} online — {JARVIS_FULL}",
        "At your service, boss. Capability matrix:",
        "",
    ]
    for c in CAPABILITIES:
        need = "AI key optional" if c["ai_api"] else "programmed (no AI key)"
        lines.append(f"• [{c['id']}] {c['name']}")
        lines.append(f"    cmd: {c['cmd']}")
        lines.append(f"    {c['desc']} — {need}")
    lines.extend(
        [
            "",
            "Standing by for your next command.",
        ]
    )
    return "\n".join(lines)
