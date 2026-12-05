# Sparlio

Sparlio is a local-friendly grocery companion: shopping lists, nearby market comparison, recipes with a dynamic portions calculator, and AI helpers (Rezept AI + Sparlio AI Hilfsdienst).

---

## Quick start (clone → run)

If you just cloned this repository, the fastest path is the setup assistant:

### 1. Open a terminal in the project folder

```bash
cd sparlio-app
```

### 2. Run the setup script

```bash
python setup.py
```

What it does for you:

1. Installs Python packages from `requirements.txt`
2. Asks for your **personal Gemini API key**
3. Creates a local `.env` file (never committed to Git)

> Get a Gemini key here: [Google AI Studio](https://aistudio.google.com/apikey)

### 3. Start the app

```bash
python server.py
# or: python -m uvicorn main:app --host 0.0.0.0 --port 8765 --reload
```

### 4. Open Sparlio in your browser

[http://127.0.0.1:8765/](http://127.0.0.1:8765/)

That’s it — you’re ready to build lists, compare markets, and try Rezept AI / Sparlio AI Hilfsdienst.

---

## Requirements

- **Python 3.10+** recommended  
- A free **Gemini API key** (for recipe/help AI features)

Optional keys (auth emails, payments, etc.) can be added later by editing `.env` or copying from `.env.example`.

---

## Manual setup (if you prefer)

```bash
pip install -r requirements.txt
copy .env.example .env   # Windows
# or: cp .env.example .env
```

Then put your key in `.env`:

```env
GEMINI_API_KEY=your_key_here
```

Start the server as shown above.

---

## Helpful tips

- Your `.env` stays **private** on your machine (it is listed in `.gitignore`).
- If `.env` already exists, `setup.py` will **not** overwrite it.
- Re-run `python setup.py` anytime after a fresh clone to reinstall dependencies.
- Help page: [http://127.0.0.1:8765/help.html](http://127.0.0.1:8765/help.html)

---

## Tests (optional)

```bash
python -m unittest tests.test_ai_creator_guard tests.test_ai_safety_guard tests.test_smart_basket tests.test_smoke_http -q
```

---

## Market data note

List-page **cheaper elsewhere** tags use `GET /api/cheaper`. By default prices/availability are **simulated** (`MARKET_DATA_PROVIDER=simulated`). To plug in a real provider later, set `MARKET_DATA_PROVIDER=real` and implement `services/marketData/real.py`.

---

## Deploy online (Render)

Sparlio is a **FastAPI** app (Python + `uvicorn`). Host it as a long-running web service — **Render** is the supported path (same idea works on Railway/Fly). Pure serverless hosts like **Vercel** are a poor fit for this full app (static pages + multi-minute Gemini chat).

### 1. Push this repo to GitHub / GitLab

### 2. Create a Render Web Service

Sparlio serves the **UI + API from one FastAPI process** (static HTML/JS under `/` and `/static` — no separate React build step).

- **Runtime:** Python 3.12  
- **Build command:** `pip install -r requirements.txt`  
- **Start command (copy-paste for Render):**

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```

  Equivalent local/production helper: `python server.py` (also binds `0.0.0.0` and reads `$PORT`).
- **Health check path:** `/health`  

Or apply the included Blueprint: [`render.yaml`](render.yaml) (same build/start).

### 3. Set environment variables in the Render dashboard

| Variable | Required | Notes |
|----------|----------|--------|
| `GEMINI_API_KEY` (+ `_2` `_3` `_4`) | **Yes — primary AI** | Free keys from [Google AI Studio](https://aistudio.google.com/apikey). More projects = more capacity. |
| `GROQ_API_KEY` / `OPENROUTER_API_KEY` / `CEREBRAS_API_KEY` / `GITHUB_MODELS_TOKEN` / `CLOUDFLARE_*` | Strongly recommended | Free-tier pool — see [`docs/FREE_AI_POOL.md`](docs/FREE_AI_POOL.md). Round-robin + cooldown on 429. |
| `MISTRAL_API_KEY` / `XAI_API_KEY` / `DEEPSEEK_API_KEY` | Optional paid backups | Used only if set. |
| `GEMINI_MODEL` | No | Default `gemini-2.0-flash` |
| `SPARLIO_API_BASE` | No | Leave empty when UI is served by this app; set full backend URL for split frontends |
| `CORS_ORIGINS` | No | `*` (default) or comma-separated origins |
| `SESSION_SECRET` | Recommended | Long random string |
| `PUBLIC_BASE_URL` | Recommended | e.g. `https://your-service.onrender.com` |
| `ADMIN_TOKEN` | Recommended for testers | Protects `/admin` APIs (`X-Admin-Token`); gates `/api/edge/metrics` |
| `DATABASE_URL` | Optional | Postgres for auth/lists in production |
| Other keys | Optional | See `.env.example` |

Never commit real keys. Locally they stay in `.env`; on Render they live in the dashboard.

### Modular backend layout

- `config/settings.py` — env / PORT / CORS / Gemini key  
- `knowledge/system_prompt.py` — hidden Sparlio product system instruction  
- `services/gemini_chat.py` — Gemini multi-turn service  
- `routes/chat.py` + `routes/health.py` — HTTP routes  
- `server.py` — production entry (`0.0.0.0` + `PORT`)

### Conversational AI endpoint

- `POST /api/chat` — multi-turn Gemini chat (`message`, `history[]` capped at **12**, `lang`)  
- `GET /api/public-config` — safe `{ apiBase }` for the frontend  
- `GET /health` — app health for load balancers  
- `GET /ready` — readiness checks (admin store / secrets / AI slots)  
- `POST /api/feedback` — public tester feedback → admin store (also used by 💬 FAB)  

See [`docs/API.md`](docs/API.md) for the wider route catalog, [`docs/FREE_AI_POOL.md`](docs/FREE_AI_POOL.md) for multi-key AI capacity, and [`docs/PERSONA_SPARLIO.md`](docs/PERSONA_SPARLIO.md) for the Sparlio character (public vs creator voice). Help page uses `static/sparlio-api.js` so fetches honor `SPARLIO_API_BASE` locally and online.

Enjoy Sparlio!
