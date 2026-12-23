# Changelog

## 1.1.0 - Security hardening and evaluation (Phase 1 and 2)
- Conversations are scoped to the browser that created them (`X-Client-Id`, stored hashed); legacy conversations are hidden.
- Backend refuses to start with default or weak `ADMIN_PASSWORD` / `AUTH_SECRET` (override: `ALLOW_INSECURE_DEFAULTS=true`).
- Login lockout, chat and admin rate limits; 429 with `Retry-After`.
- Request-id logging to `backend/data/logs/app.log`, admin action log, catch-all 500 handler with no stack traces to clients.
- CORS restricted to the needed methods and headers.
- App factory moved to `app/factory.py`; `app/main.py` only exposes `app`.
- Default thresholds updated to `OUT_OF_DOMAIN_THRESHOLD=0.50`, `RELATIVE_MARGIN=0.10` (from probe results on the sample documents).
- New: `scripts/evaluate.py` and `evaluation/eval_set.json` (67 questions); tests 33 -> 62.
