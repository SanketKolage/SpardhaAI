# Commercial readiness checklist (not yet complete)

## Already implemented in this codebase
- [x] Independent backend+frontend server, local runnable code, mobile responsive layout
- [x] English/Marathi UI, questions and explanations
- [x] Server-grade password hashing, signed tokens, user data isolation, admin-only controls
- [x] Practice sessions, mock timer, server-side result verification, analytics, study planner
- [x] Reviewed-only retrieval (lexical prototype), Gemini first + OpenAI fallback
- [x] Test-mode Razorpay order creation, payment signature and provider capture verification
- [x] Review workflow for MCQs and sources, audit trail
- [x] Automated API tests

## Must finish before accepting paying students
- [ ] GitHub repository source push and independent cloud deployment (currently not deployed)
- [ ] Production PostgreSQL instance, migration strategy (Alembic), backup restore drill
- [ ] Real email verification, password reset, refresh/revocation and abuse controls
- [ ] Redis-backed rate limiting, request tracing, health monitoring, error alerts
- [ ] Secure and fully tested recurring Razorpay subscriptions including webhook signature verification, retries, failed payments, cancellation, invoices, refunds and entitlement gates
- [ ] Verified and licensed comprehensive question bank, exam-year categories, official answer keys where applicable
- [ ] Verified and appropriately licensed full-text materials; vector embedding/RAG indexing rather than current lexical retrieval
- [ ] Quality evaluation for Marathi/English AI answers, prompt injection and hallucination tests
- [ ] Daily current-affairs ingestion pipeline with publisher permission and human review
- [ ] Educator-led content QA, data retention policy, privacy policy, refund policy, terms, accessibility and security review
- [ ] End-to-end browser testing on phones, load tests, vulnerability testing
- [ ] Budget alerts and strict AI usage quotas to prevent unexpected charges

## Required secrets, entered ONLY into hosting provider's secret manager
- `SECRET_KEY`: cryptographic app secret
- `DATABASE_URL`: PostgreSQL connection URL
- `GEMINI_API_KEY` and/or `OPENAI_API_KEY`: AI inference providers, optional until verified content exists
- `RAZORPAY_KEY_ID` (rzp_test_*) and `RAZORPAY_KEY_SECRET`: test order creation only
- Administrator access is granted through the trusted server shell only.

No real Razorpay charges are permitted by this implementation. **Do not substitute live keys.**

## Security patch
Registration no longer grants admin by email. Verify ownership independently and run `python -m app.manage EMAIL --verified-owner` in a trusted server shell. Existing databases require an audit of previously granted administrators. Fixed HTTP request class collision and duplicate verification extending expiry. These changes do not constitute a full security audit.
