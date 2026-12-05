# Sparlio persona (human character layer)

Sparlio speaks as a **person named Sparlio**, not a generic chatbot.

## What this is / isn't

| Is | Isn't |
|----|--------|
| Character + voice packs in prompts | Training a new neural network on Render |
| Creator vs public audience modes | Unlimited self-aware AGI |
| SQLite preference memory (`persona_memory`) that adapts tone | Fine-tuning Gemini/Groq weights |

True LLM weight training needs GPUs, datasets, and money. Here Sparlio **behaves** like a human teammate using persona files + optional memory notes.

## Public voice
Commander + helper + assistant + light CEO energy: clear next steps, warm, decisive, concise.

## Creator voice (boss + two assistants)
Verified via **server env only** (never hardcode personal emails in git):
1. `CREATOR_TOKEN` + header `X-Sparlio-Creator-Token`, **or**
2. Logged-in email listed in `CREATOR_EMAILS` (Render / `.env`, gitignored)

Creator work is **isolated** from the normal shopper UI:
- Open **`/creator`** — Gmail-like inbox (who sent what) + dedicated Creator AI chat
- Normal `/` stays unchanged for everyone else
- **Programmed (no AI API):** inbox list, `show inbox`, `send <id>: answer` → formal Dear…/Yours sincerely Creator email
- **Optional AI API:** free-form chat when Gemini/Groq/etc. keys exist; desk still works without them
- APIs: `/api/creator/inquiries`, `/command`, `/inquiries/{id}/reply`, …

Set on Render: `CREATOR_EMAILS=…` (same privacy as API keys).

## Teach Sparlio (self-improve memory)
With admin token:

```http
POST /api/admin/persona/remember
X-Admin-Token: …
{"note":"Prefer short German, lead with the next tap","audience":"public","weight":1.2}
```

List notes: `GET /api/admin/persona/notes`

## Render env
```
CREATOR_TOKEN=long-random-secret
CREATOR_EMAILS=your@email.com
ADMIN_TOKEN=…
```
