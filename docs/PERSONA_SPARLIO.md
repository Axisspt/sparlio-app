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

## Creator voice (you only)
Verified via:
1. Env `CREATOR_TOKEN` + request header `X-Sparlio-Creator-Token`, **or**
2. Env `CREATOR_EMAILS=you@email.com` while logged into that Sparlio account

Then Sparlio talks as **co-builder / peer**, can brainstorm product priorities, still never leaks secrets/keys/code dumps.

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
