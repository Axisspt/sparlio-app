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
Verified via:
1. Env `CREATOR_TOKEN` + request header `X-Sparlio-Creator-Token`, **or**
2. Logged-in email in `CREATOR_EMAILS` **plus built-in** `sap.yubraj@gmail.com`

When that account is logged in:
- Konto shows **Creator Cockpit** (Ops + Product dual report, command bar, feedback inbox)
- Chat/Help AI flips to **creator mode** (boss protocol)
- APIs: `GET /api/creator/briefing`, `GET /api/creator/inbox`, `POST /api/creator/command`

Sparlio Ops + Sparlio Product report to you; public users never see this layer. Still never leaks secrets/keys/code dumps.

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
