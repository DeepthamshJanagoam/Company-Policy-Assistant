# Company Policy Assistant (RAG + Ollama)

A ChatGPT-style chatbot that answers employee questions **only** from uploaded company policy documents. Everything runs locally: Ollama (Gemma 4 e2b + nomic-embed-text), ChromaDB, FastAPI and a React frontend. No cloud AI APIs.

> **Status: prototype (security hardening in progress).** Suitable for local demos and a supervised pilot. Not production-ready yet: see *Security* and *Known limitations*.

> The five documents in `backend/sample_policies/` are **fictional demonstration content** (company "Northwind Dynamics"). They are not real policies.

## Architecture

```
React (Vite, Tailwind)  --REST-->  FastAPI  --HTTP-->  Ollama (gemma4:e2b, nomic-embed-text)
                                      |
                          ChromaDB (vectors)   SQLite (documents, conversations)
```

**Ingestion** (admin upload / re-index): extract text per page (PyMuPDF for PDF, python-docx for DOCX) -> chunk (size/overlap configurable, chunks never cross a page) -> embed with `nomic-embed-text` -> store in ChromaDB with filename, page, section and chunk index. Files are SHA-256 hashed to block duplicate uploads.

**Question answering** (`POST /api/chat`):
1. Embed the question (short follow-ups like "and for sick leave?" are enriched with the previous question **for search only**).
2. Search ChromaDB (top-k, cosine similarity).
3. **Backend relevance gate:** if no chunk reaches `SIMILARITY_THRESHOLD`, the LLM is never called. A best score below `OUT_OF_DOMAIN_THRESHOLD` gives the "unrelated question" reply; otherwise the standard "couldn't find this information" reply.
4. Otherwise the relevant chunks are sent to Gemma with a strict system prompt (`backend/app/prompts/policy_prompt.py`). The model can answer `[[NOT_FOUND]]` or `[[OUT_OF_SCOPE]]`, which the backend maps to the safe replies.
5. **Citations are built by the backend from retrieval metadata**, never from model text. The model only writes `[S1]`-style markers; unknown markers are dropped. Chat history is passed only to resolve references, and the prompt forbids using it as a fact source.

Outcomes: `answered`, `not_covered` (policy topic missing from the documents), `out_of_scope` (unrelated to policies) and `no_documents` (nothing indexed).

## Prerequisites (Windows)

- Ollama running, with the models installed (check with `ollama list`):
  ```powershell
  ollama pull gemma4:e2b
  ollama pull nomic-embed-text
  ```
- Python 3.11 or 3.12 and Node.js 18+ with npm.

## Backend setup

```powershell
cd company-policy-assistant\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1      # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env                      # REQUIRED: set a strong ADMIN_PASSWORD and a long random AUTH_SECRET
```

Index the sample policies (optional shortcut; you can also upload them in the UI):

```powershell
python -m scripts.ingest_samples
```

Start the API:

```powershell
uvicorn app.main:app --reload --port 8000
```

Check it: http://localhost:8000/api/health (interactive docs at `/docs`).

The backend **refuses to start** while `ADMIN_PASSWORD` or `AUTH_SECRET` still has a default or weak value, and prints how to fix it. Generate a secret with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Frontend setup

In a second PowerShell window:

```powershell
cd company-policy-assistant\frontend
npm install
npm run dev
```

Open http://localhost:5173. The dev server proxies `/api` to port 8000.

## Using the app

- **Employees** just ask questions in the chat. Click a source to see the exact excerpt that was used.
- **Administrators**: sidebar -> *Document management* -> sign in (default `admin` / `change-me`, set in `.env`). Upload PDF/DOCX files, see status, page and chunk counts and errors, re-index and delete. Tick *Replace existing document* to upload a new version of a file with the same name.
- *Settings* shows live status of Ollama, both models and the vector database.

## Security (current state)

- **Admin login** is still a prototype: one shared account from `.env`, a signed expiring token, no password hashing. Real SSO is a later phase.
- **Startup check:** the backend will not start with default or weak admin credentials or secret.
- **Login lockout:** 5 failed attempts per IP or username in 15 minutes locks login for the rest of the window (HTTP 429, even for the right password).
- **Rate limits:** chat is limited per browser (15 per minute) and per IP (60 per minute); admin calls are limited too. Limits are in memory and reset when the backend restarts.
- **Private conversations:** each browser gets a random private id (sent as `X-Client-Id`, stored only as a SHA-256 hash). One employee cannot list, open, clear or delete another's conversations, and "Clear chat history" only clears your own. This separates chat histories but is **not a login**: anyone using the same browser profile shares one history. Conversations from before this change are kept in the database but are hidden from everyone.
- **Logging:** `backend/data/logs/app.log` (rotated) records each request with a request id, chat outcomes (category, score, timing; question text only if `LOG_QUESTIONS=true`), login failures and admin actions. Error responses include the request id so a problem can be traced. Unexpected errors return a generic message, never a stack trace.
- Still missing before real production use: SSO, HTTPS, per-user accounts and audit trail, upload content validation. See the audit notes and roadmap.

## Replacing the sample documents with real policies

1. Sign in as admin and delete the five sample documents.
2. Upload your PDF/DOCX files. Use text-based files; scanned/image-only PDFs have no extractable text and are rejected (no OCR).
3. Re-check the thresholds (next section), since scores depend on your documents' wording.
4. For an updated policy, upload with *Replace* ticked. After changing chunk settings in `.env`, use *Re-index*.

Page citations: PDFs use exact page numbers. DOCX has no fixed pagination, so a DOCX is cited by page only if it contains page breaks; otherwise by section heading.

## Tuning relevance thresholds

Cosine scores vary with document style, so the defaults (`SIMILARITY_THRESHOLD=0.55`, `OUT_OF_DOMAIN_THRESHOLD=0.42`) are **starting values that have not been verified against your real models**. Check them with real questions (this does not call the LLM):

```powershell
python -m scripts.probe "How many sick days do I get?" "Who won the cricket world cup?" "What is the sabbatical policy?"
```

Choose a `SIMILARITY_THRESHOLD` below the scores of genuine policy questions and above off-topic ones, edit `.env`, and restart the backend.

## Evaluating answer quality

`backend/evaluation/eval_set.json` holds 67 questions about the sample policies (direct facts, conditions, paraphrases and typos, multi-document questions, the deliberate conflict, follow-ups, topics not covered, unrelated and personal questions, prompt-injection attempts), each with an expected outcome.

```powershell
python -m scripts.evaluate --validate-only    # checks the set itself, no Ollama needed
python -m scripts.evaluate --no-llm           # retrieval and relevance gate only (fast, never calls Gemma)
python -m scripts.evaluate                    # full run with real Gemma answers
python -m scripts.evaluate --runs 3           # repeat to find flaky answers
python -m scripts.evaluate --category conflict,not_covered
python -m scripts.evaluate --fail-under 0.9 --max-false-refusal 0.1 --max-unsupported 0.05
```

It needs Ollama running and the sample policies indexed (`python -m scripts.ingest_samples`). It reports answer accuracy, false refusal rate, unsupported-answer rate (a hallucination proxy: refusal-expected questions that got an answer), refusal accuracy, citation correctness, retrieval hit rate, answers containing numbers not found in their sources, and latency, plus every failing question with the reason. Reports are saved to `backend/evaluation/reports/`. Checks are keyword-based, so a correct answer phrased unexpectedly can fail; add alternatives to `must_contain` when that happens. For your real policies, copy the file and write questions with the same fields (`--set path`).

## Tests

```powershell
pip install -r requirements-dev.txt
pytest
```

62 tests with a mocked Ollama (no model loads) cover the items below, plus conversation privacy, startup security checks, login lockout, rate limits, safe error responses, request-id logging, CORS, and the evaluation harness itself: answerable questions with correct page citations, answers spread over several chunks, unrelated questions (LLM never called), policy topics not in the documents, ambiguous follow-ups, conflicting documents, empty questions, invalid / corrupted / textless uploads, duplicates, replace, delete and re-index, admin-only endpoints, fabricated citation markers, prompt-injection tag stripping, and Ollama-down / model-missing errors.

## Suggested manual test questions (sample documents)

| Question | Expected |
|---|---|
| How many days of annual leave can I carry forward? | 5 days, leave policy page 1 |
| What is the hotel limit for a trip to Pune? | INR 4,000/night (not a metro city), travel policy |
| What is the sabbatical leave policy? | "couldn't find this information" fallback |
| Who won the football world cup? | Unrelated-question reply |
| When do I need a medical certificate for sick leave? | Documents **conflict**: 2 consecutive days (leave policy) vs 3 (code of conduct). The conflict is deliberate. |

## Troubleshooting

| Symptom | Fix |
|---|---|
| Banner "Ollama is not running" | Start Ollama (tray app, or `ollama serve`). Check `OLLAMA_BASE_URL`. |
| "Model ... is not installed" | `ollama pull gemma4:e2b` / `ollama pull nomic-embed-text` |
| First answer is slow | The model is loading into GPU memory. Raise `OLLAMA_TIMEOUT_SECONDS` if it times out. |
| Out-of-memory / very slow on the GPU | Lower `OLLAMA_NUM_CTX` (e.g. 2048) or `RETRIEVAL_TOP_K` (e.g. 3). |
| Backend exits with "Refusing to start with insecure settings" | Set a strong `ADMIN_PASSWORD` and `AUTH_SECRET` in `backend\.env` (see Backend setup). |
| Admin login says "Too many failed login attempts" | Wait for the lockout window (15 minutes by default) or restart the backend. |
| Real policy questions get the "couldn't find" reply | Lower `SIMILARITY_THRESHOLD` (use `scripts.probe`). |
| Off-topic questions reach the model | Raise `SIMILARITY_THRESHOLD` / `OUT_OF_DOMAIN_THRESHOLD`. |
| Upload says "No extractable text" | The file is scanned or image-only. Export a text-based PDF. |
| Frontend: "Cannot reach the backend" | Start `uvicorn` on port 8000 in the backend folder. |
| Something failed and the message shows a reference code | Search `backend\data\logs\app.log` for that request id. |
| Chroma errors after changing the embedding model | Delete `backend\data\chroma` and re-index every document. |

## Project layout

```
backend/app/       main.py, config.py, api/routes.py, services/ (ollama, embedding, document, retrieval, rag),
                   database/ (SQLite + ChromaDB), prompts/, schemas/, models/, security.py
backend/scripts/   generate_sample_policies, ingest_samples, probe
backend/tests/     pytest suite
frontend/src/      components/, pages/, hooks/, services/
```

## Known limitations

- Answers arrive in one piece with a loading indicator, not streamed token by token.
- No OCR. DOCX page numbers exist only when the file has page breaks.
- Duplicate detection is by exact file hash and file name; the same content re-saved with different metadata counts as a different file.
- Conversations are private per browser, not per employee account (no employee login yet).
- Rate limits and login lockout are in memory, per backend process.
- Small local models can still misread context. The backend gates and citation handling reduce that risk but do not remove it.
