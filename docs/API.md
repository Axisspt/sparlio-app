# Sparlio API (tester-critical)

Human catalog of live routes. Full OpenAPI remains at `/docs` when the app is running.

## Always-on

| Method | Path | Notes |
|--------|------|--------|
| GET | `/health` | Liveness for Render |
| GET | `/ready` | Readiness checks (DB / admin store / secrets present) |
| GET | `/api/health` | Alias of `/health` |
| GET | `/api/public-config` | Same-origin API base + AI configured flags |

## AI chat

| Method | Path | Notes |
|--------|------|--------|
| POST | `/api/chat` | Primary chat (`help` \| `recipe`) |
| POST | `/api/chat/stream` | Additive SSE |
| GET | `/api/chat/health` | Chat subsystem ping |

## Auth (additive hardening)

| Method | Path | Notes |
|--------|------|--------|
| POST | `/api/auth/signup` | Rate-limited |
| POST | `/api/auth/login` | Rate-limited |
| POST | `/api/auth/verify` | OTP rate-limited |
| POST | `/api/auth/logout` | Additive ack — clients drop token |

## Payments

| Method | Path | Notes |
|--------|------|--------|
| POST | `/api/create-checkout-session` | Rate-limited; optional `Idempotency-Key` |
| GET | `/api/payment-success` | Sandbox gated on Render |
| POST | `/api/stripe/webhook` | Strict signature on Render |

## Admin & feedback

| Method | Path | Auth |
|--------|------|------|
| POST | `/api/feedback` | Public (rate-limited) → admin store |
| GET/POST | `/api/admin/*` | `X-Admin-Token` |
| GET | `/api/admin/audit` | Security/payment audit trail |
| POST | `/api/ops/cron/backup` | `X-Cron-Secret` or admin token |
| GET | `/admin` | Admin portal UI |

## Edge / ops

| Method | Path | Notes |
|--------|------|--------|
| GET | `/api/edge/capabilities` | Feature discovery |
| GET | `/api/edge/metrics` | Metrics (token when `ADMIN_TOKEN` set) |
| POST | `/api/edge/client-event` | Browser error breadcrumbs |

## Realtime public data

| Method | Path |
|--------|------|
| GET | `/api/realtime/status` |
| GET | `/api/realtime/pulse` |
| GET | `/api/realtime/shops` |
| GET | `/api/realtime/weather` |

## Support

| Method | Path |
|--------|------|
| POST | `/api/support/contact` |
| POST | `/api/support/rating` |
| POST | `/api/support/exit-survey` |
| POST | `/api/support/ai-chat` | Legacy; prefer `/api/chat` |

Set `ADMIN_TOKEN` on Render for the admin portal and gated metrics.
