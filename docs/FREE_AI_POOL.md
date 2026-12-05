# Sparlio free AI pool (multi-key failover)

Goal: keep chat working for many testers even when one free API key hits rate limits.

Secrets never live in git — only in Render **Environment**.

## How it works

1. `ai_config.json` lists provider slots (models + endpoints).
2. `ai_manager.py` load-balances across **configured** slots (round-robin).
3. On `429` / quota, that slot cools down (~45s) and the next healthy slot is used.
4. Frontend still calls `POST /api/chat` — no UI change.

## Recommended free / low-cost sign-ups

| Slot env vars | Provider | Notes |
|---|---|---|
| `GEMINI_API_KEY` … `_4` | [Google AI Studio](https://aistudio.google.com/apikey) | Best quality free Flash models. Use **separate Google projects** for more keys. |
| `GROQ_API_KEY`, `GROQ_API_KEY_2` | [console.groq.com](https://console.groq.com) | Permanent free plan; high RPM but daily caps. |
| `OPENROUTER_API_KEY`, `_2` | [openrouter.ai](https://openrouter.ai) | Use `:free` / `openrouter/free` router (~50 req/day free unless credits purchased). |
| `CEREBRAS_API_KEY` | [cerebras.ai](https://inference.cerebras.ai) | Trial credits (often needs card). |
| `GITHUB_MODELS_TOKEN` | [GitHub Models](https://github.com/marketplace/models) | GitHub PAT with Models access. |
| `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID` | [Workers AI](https://developers.cloudflare.com/workers-ai/) | ~10k Neurons/day free. |
| `DEEPSEEK_API_KEY` | DeepSeek | Optional credit/paid backup. |
| `MISTRAL_API_KEY` / `XAI_API_KEY` | Mistral / xAI | Usually paid — optional backups. |

## Render setup (copy checklist)

1. Open your Web Service → **Environment**.
2. Add as many of the free keys as you can (start with 2–4 Gemini projects + Groq + OpenRouter).
3. Redeploy (or wait for auto-deploy from `main`).
4. Check `GET /health` → `providers` should show multiple `true` slots.
5. Admin radar: `/admin` with `ADMIN_TOKEN`.

## Capacity sketch (order of magnitude)

| Keys configured | Rough concurrent tester comfort |
|---|---|
| 1 Gemini only | Breaks fast under shared demos |
| 2–3 Gemini + Groq | Dozens of light chats/hour |
| Full free pool (Gemini×4 + Groq×2 + OpenRouter + Cloudflare) | Best chance for 50–100 light testers |

Free tiers still have **daily** caps. More keys / projects = more headroom. There is no unlimited free AI API.

## Ops

- Hot-swap models by editing `ai_config.json` (no Python rewrite).
- Probe configured slots: `python scripts/probe_ai_pool.py`
- Metrics: `GET /api/edge/metrics` (admin token when set) → `counters` / chat stats.
