# SpardhaAI release 0.5.0 — functionality and security audit

This release remains a **free-hosted beta, not yet a commercial production launch**. It is a standalone site, not a ChatGPT site. The existing reviewed-content policy and ₹149 Premium / ₹299 Pro plans are preserved.

## Implemented
- Revocable 24-hour sessions, logout, password change invalidates prior sessions; hashed, one-time, 30-minute verification/recovery links, generic recovery responses. Existing users must sign in again. Email links use HTTPS and never expose codes in API replies.
- HTTPS Resend email integration (optional SMTP alternative off free Render), account settings and recovery UI. Set APP_PUBLIC_URL, RESEND_API_KEY, SMTP_FROM to a verified sender; test actual inbox delivery before requiring email verification.
- Admin-only question/source details, question search, source editing and unpublish, private PYQ page search/pagination, candidate filters, reject/restore, audit events. All imported records remain private and candidates are drafts; no automated publishing. Review source rights, bilingual text, answer key, explanations before approval.
- Payment status and history; direct and signed webhook recovery for test captures and full refunds; duplicate captures cannot renew twice. Optional 12-cycle monthly recurring subscriptions, validated TEST plan prices, captured-charge webhook grants expiry, cancellation stops future renewals while keeping paid test access through expiry. Live credentials always rejected. Real provider tests require owner test keys, TEST plan IDs and webhook secret; no live mode.
- Student practice idempotency, mock resume and result review, accurate duration/count, mobile layout, account and core study labels in Marathi/English. Some administrative and secondary messages remain English.
- Health includes database connectivity, API body size cap, session and student isolation tests, CI workflow and local browser smoke script.

## Paid test setup
Create *test-mode* plans in Razorpay: INR 14900 paise and 29900 paise, period monthly, interval 1. Set RAZORPAY_KEY_ID (rzp_test_ prefix), RAZORPAY_KEY_SECRET, RAZORPAY_PREMIUM_PLAN_ID, RAZORPAY_PRO_PLAN_ID, RAZORPAY_WEBHOOK_SECRET in host environment. Configure only TEST webhook https://spardhaai-api-pueo.onrender.com/api/billing/webhook for payment.captured, refund.processed, subscription.charged, subscription.authenticated/activated/cancelled/completed/halted/pending/paused/resumed. Checkout does not grant recurring access; only verified captured test charges do. Confirm webhook retries, refunds, cancellation, renewal, expiry, reconciliation and customer-facing receipt delivery in provider test environment. Provider callbacks are not guaranteed to arrive in order; the application records charge identifiers and compares cycle expiry. If an external payment creation times out, reconcile in dashboard before retrying. Manual payment and recurring access cannot be initiated together; a previously issued unpaid order should not be paid during a recurring agreement. Historical full refunds only revoke a current matching entitlement; manual review is required for complex historic refunds or prorating.

## Required before paying students
1. Owner enrolls securely, verifies content and source rights (141 PDFs are not themselves verified answers), publishes reviewed question bank and RAG corpus, checks Marathi language accuracy.
2. Set chosen Gemini/OpenAI credentials; verify grounded answers, refusal and quotas, explicitly opt in to embeddings if budget permits. The source-only fallback is not generative AI.
3. Connect an email delivery provider and verified sender/domain; configure and deliver real recovery and verification emails. Email verification currently optional for beta. Set and validate transactional email policies, consent/privacy, terms, cancellation/refund policy and support details before launch.
4. Test Razorpay TEST integration using actual provider sandbox, verify merchant/KYC and legal requirements; owner must approve any live-payment change. This code intentionally rejects live keys.
5. Free Render Postgres is temporary: the existing database was created 12 December 2026 and reports expiry 11 January 2027. Migrate it before expiry and regularly back up and restore test copies. Free compute sleeps, has restricted resources, and is not an uptime SLA. Persistent multi-instance rate limiting, load testing, security review, monitoring/alerting and data retention remain launch gates. No infrastructure charges authorized.

## Reproduce tests
`python -m pip install -r requirements.txt`
`python -m pytest -q --disable-warnings`
`node --check static/app.js`
`python -m pip install playwright && python -m playwright install chromium --only-shell`
`python scripts/browser_smoke.py`
Browser smoke uses a disposable local database and fake owner token only; never production records. CI executes these checks in GitHub Actions. No credential or private PDF is committed.

## Backup and restore (owner workstation, not GitHub)
Use `pg_dump --format=custom --no-owner --no-privileges --file=spardhaai-private.dump "$DATABASE_URL"` on a trusted workstation using external Postgres connection details; encrypt and store privately; verify `pg_restore --list spardhaai-private.dump`. Test restore into a separate empty Postgres database using `pg_restore --exit-on-error --no-owner --no-privileges --dbname="$RESTORE_DATABASE_URL" spardhaai-private.dump`. Verify counts and authentication in a separate staging instance. Never restore over production without a tested rollback and owner's approval.

## Local verification record (12 December 2026)
- Python API regression: 19 passed (mock provider and local database tests).
- JavaScript syntax and Python compile checks passed.
- Chromium smoke: all 10 checks passed; registration, practice, timed mock save/resume, planner, analytics, no-source tutor, test checkout gating, settings, admin draft, Marathi/mobile layout and sign-out. No uncaught JavaScript errors.
- Email delivery, actual model calls and actual provider checkout/webhook deliveries were not performed; credentials are intentionally absent. Mocked provider tests are not equivalent to external integration tests.
