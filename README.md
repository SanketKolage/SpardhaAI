# SpardhaAI

An independently deployable **Marathi + English MPSC preparation beta**. No ChatGPT hosting dependency. Built with FastAPI, SQLAlchemy, vanilla JavaScript and CSS; works without a paid frontend build service.

**Current state:** development/beta. The UI and APIs work with illustrative questions. NOT yet suitable for paid students. See [launch checklist](docs/LAUNCH.md).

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
- Tutor: Only approved source excerpts; Gemini first, OpenAI fallback. If no sources are reviewed, answer clearly states it cannot verify. Configured API calls incur potential usage charges.
- Question bank: Explicit review gate, source field, bilingual question text, admin-only content creation/review API.
- Billing: Razorpay **TEST-only** orders; strict rzp_test key check, payment signature and captured payment status checked on server. No live keys or automatic renewals. Existing account access is currently free; premium entitlement gates are not yet deployed.
- Audit: Admin content operations logged.

## Run tests

```bash
pytest -q
```

## Deploy independently

Use a Python service host (Render, Railway, Fly.io, VPS) and managed PostgreSQL. Start command: `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`. Serve both frontend and API from the same service to avoid cross-site authentication errors. Set a **strong permanent** `SECRET_KEY`, `DATABASE_URL`, `CORS_ORIGINS`, and `ADMIN_EMAILS` before first registration. Add TLS, monitoring, backups and managed rate limits for real users. A domain is optional at beta stage.

## Notes

- Sample MCQs are original illustrative content and deliberately marked **unreviewed**.
- No paid content, official MPSC affiliation or official answer keys are represented.
- The initial GitHub repository had a 403 integration write error. Upload this source ZIP to the repository yourself if app permissions are not fixed.

Administrator setup: `python -m app.manage EMAIL --verified-owner` after independently verifying account ownership.

### Latest release: 0.5.0
See [the release audit and owner configuration checklist](docs/RELEASE-0.5.md). Existing sessions require a new login after upgrading. All paid features are test-only and all unreviewed PYQ material stays private.
