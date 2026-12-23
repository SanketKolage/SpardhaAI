# Mentrix (formerly SpardhaAI)

An independently deployable **Marathi + English MPSC preparation beta**. No ChatGPT hosting dependency. Built with FastAPI, SQLAlchemy, vanilla JavaScript and CSS; works without a paid frontend build service.

**Current state (0.9.1):** production-oriented beta. The UI and APIs support reviewed real content and explicitly opt-in illustrative practice. NOT yet suitable for paid students. See [launch checklist](docs/LAUNCH.md).

## Run locally (Python 3.11+)

```bash
python -m venv .venv
source .venv/bin/activate # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env # Windows: copy .env.example .env
# Configure SECRET_KEY and optionally DATABASE_URL, API keys
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Environment variables in `.env` must be exported by your shell or loaded by your deployment platform. Alternatively use `uvicorn app.main:app --env-file .env` (uvicorn standard package). Open http://127.0.0.1:8000. Documentation: http://127.0.0.1:8000/api/docs.

`DATABASE_URL=sqlite:///./spardhaai.db` is suitable for a single developer machine; PostgreSQL with persistent storage and backups is required for multi-user deployment. Production startup should use migrations and a stable secret (this version creates tables on boot for local convenience).

## Architecture

- Auth: 7-day signed JWT, scrypt-hashed passwords, server-enforced admin roles (grant only via trusted server shell after verifying ownership).
- Learning: Student-owned attempts and study plan, server-verified MCQ scoring and analytics.
- Tutor: Default: CPU-only bilingual BM25 + sparse hashed character-vector similarity, rank fusion, reviewed source citations, exact reviewed MCQ answers, direct bounded arithmetic/percentage/average calculations, and evidence-aware abstention. No API keys or model weights required. External Gemini/OpenAI generation and optional remote embeddings remain off unless the owner explicitly enables ALLOW_BILLABLE_AI=true. See [release 0.7](docs/RELEASE-0.7.md).
- Question bank: Explicit review gate, private owner-installed source-bound digest catalog for 683 prepared MPSC records, year-specific practice and mocks, diagram support, owner-only content review and immutable provenance. Private review JSON and its digest catalog are not committed.
- Billing: Razorpay **TEST-only** orders; strict rzp_test key check, payment signature and captured payment status checked on server. Test-only recurring lifecycle and paid-plan entitlements; no live keys. Plan limits are server enforced, with daily quotas in IST.
- Audit: Admin content operations logged.

## Run tests

```bash
pytest -q
```

## Deploy independently

Use a Python service host (Render, Railway, Fly.io, VPS) and managed PostgreSQL. Start command: `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`. Serve both frontend and API from the same service to avoid cross-site authentication errors. Set a **strong permanent** `SECRET_KEY`, `DATABASE_URL`, `CORS_ORIGINS` before first registration. Add TLS, monitoring, backups and managed rate limits for real users. A domain is optional at beta stage.

## Notes

- Sample MCQs are original illustrative content and deliberately marked **unreviewed**.
- No paid content, official MPSC affiliation or official answer keys are represented.
- The GitHub repository is the deployment source. Never commit secrets or private review packages.

Administrator setup: `python -m app.manage EMAIL --verified-owner` after independently verifying account ownership.

### Latest release: 0.5.0
See [the release audit and owner configuration checklist](docs/RELEASE-0.5.md). Existing sessions require a new login after upgrading. All paid features are test-only and all unreviewed PYQ material stays private.

### 0.6 — source-matched PYQs and official updates
Real reviewed content is selected by default. Samples are an explicitly separate optional sandbox. Original private PDFs, OCR pages and draft candidates remain in private storage, never in this repository. The admin API `GET /api/admin/pyq/matches` returns deterministic matches for supported 2023/2024 final-key tables (Set A). A key match is not a question review: compare the actual paper, question number, all four options and booklet before submitting `POST /api/admin/pyq/publish` with the review schema in API docs. Cancels, missing key pages and mismatches are rejected. Published questions are immutable; unpublish if a correction is required. Source labels explicitly identify supplied copies, not independent publisher certification. No fabricated reasoning is generated from bare answer keys. Other years and Talathi drafts require reliable official keys, source authentication, and OCR review.

`GET /api/updates` reports cached official-source headlines, real publication dates, source links, last successful refresh, and failure state. Sources: PIB press releases RSS and verified MPSC official Telegram channel. Runs at startup and every six hours while awake; free Render sleeps, so refresh timing is not guaranteed. No paid cron, AI calls, or live payments enabled. Existing paid-provider credentials and approval obligations remain unchanged.

0.6.1 adds a visible final-key review panel with linked OCR candidates and an official PIB archive fallback if RSS fails. The archive's dates are date-only. Failed source refreshes retry every 15 minutes while awake; success is refreshed every six hours. Redirects stay restricted to the same official source hosts.

### 0.8 — commercial-readiness engineering
See [the updated launch checklist](docs/LAUNCH.md) for the private review-bank workflow, owner gates, test-only subscription limits and free-host constraints. Source-bound records remain private until individual owner approval.

### 0.9 — source evidence and operations
Structured private Talathi candidate identity/dedup, explicit final-key approval, persistent rate limiting, account data export/closure, operations panel, PostgreSQL regression and synthetic dump/restore drill. Private content is never committed and owner approval is required. See [Operations](docs/OPERATIONS.md) and [Launch](docs/LAUNCH.md).

### Mentrix web release (0.14.17)
The existing repository, database, API URLs, session storage and payment configuration are intentionally preserved. The public brand is Mentrix; the tutor is named Mivo. The original generated illustration and supplied logo are stored locally, with no third-party image dependency. Tutor chat export is an explicit local download; prompt shortcuts do not send messages. Focus timing uses the browser clock while navigating and is reset when the account changes or the page reloads. No new external services, charges or live billing settings are introduced.
