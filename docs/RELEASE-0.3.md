# SpardhaAI 0.3 — independent beta
- Existing UI and language toggle kept; some newly added administrative labels are English.
- Server-side mock snapshots with owner authorization, deadlines and idempotent grading; no official scoring rubric claimed.
- Reviewed question list by default; illustrative demos explicitly separated. Drafts are not available through the student endpoints.
- Private page staging import, editable question drafts, publish/unpublish audit, subscription and audit listings.
- Gemini then OpenAI fallback, ranked lexical retrieval across reviewed sources and reviewed questions. This is not vector retrieval; no AI credentials are included. Daily tutor request caps are 5/30/80.
- Razorpay test-only, immutable order price and plan, captured-payment verification, same-plan renewal extension. No automatic recurring billing, refunds or live payments.
- Persistent database tables are additive; free PostgreSQL expiration must be managed before student onboarding.
- Browser session bearer tokens, scrypt, role checks, request throttling and security headers. Email verification/reset, external security audit, stronger distributed rate limiting and backups still needed before commercial launch.
- To stage PDFs locally: install PyMuPDF, Tesseract with Marathi and English language data; run scripts/ingest.py ARCHIVE --db pyq.sqlite --limit 10000; then scripts/export_pages.py pyq.sqlite private-pages.json. Add --ocr for OCR. Import JSON in admin UI. Keep private content off GitHub. No content is automatically approved. Match answer booklet and final key and verify translations before publishing.
- Owner must configure AI provider keys, test Razorpay keys, verified administrator account, and review content. Live keys are rejected.

## 0.3.1
Server-side mock answer autosave and resume; on timeout, only answers saved before the server deadline are graded.
For free hosting without a shell, configure OWNER_EMAIL to your account email and OWNER_SETUP_TOKEN to a freshly generated random 32+ character token in the Render Environment dashboard. Register/sign in to the matching account, expand Owner setup on the dashboard and enter the token yourself. Enrollment is disabled without both environment variables, only succeeds once, and requires no existing administrator. Remove the setup token after using it. Never commit it or send it by chat.
