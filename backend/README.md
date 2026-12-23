# Backend

FastAPI service. See the [main README](../README.md) for full setup. Quick start:

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8000
```

Endpoints: `POST /api/chat`, `GET /api/documents`, `POST /api/documents/upload`, `DELETE /api/documents/{id}`,
`POST /api/documents/{id}/reindex`, `GET /api/health`, plus `/api/auth/login` and `/api/conversations*`.
Document endpoints need an admin bearer token from `/api/auth/login` (prototype auth only).

Quality checks: `python -m scripts.evaluate --help`. Security notes and logging: see the main README.
All `/api/chat` and `/api/conversations*` calls need an `X-Client-Id` header (the frontend sends one automatically).
