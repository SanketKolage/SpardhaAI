# SpardhaAI deployment (beta)
This repo deploys a **single FastAPI service** hosting both the UI and APIs on Render, with Render Postgres. It is not approved for collecting live payments.
## Environment
Render Blueprint provisions free web + free Postgres. SECRET_KEY generated; AI and Razorpay keys intentionally not set.
Gemini key: GEMINI_API_KEY (optional). OpenAI key: OPENAI_API_KEY (optional; paid usage).
Payments only accept test-mode Razorpay keys and must not be activated for actual customers.
## Verify
GET /api/health => status ok; GET / => UI; /api/docs => API docs; test register, login, mock tests, analytics, study plan and admin permissions.
## Constraints
Free Render instances may sleep; free Postgres is time-limited. The question bank is illustrative and unverified, and tutor answers require reviewed source materials. This is a controlled beta, not a commercial release.
