# SpardhaAI 0.14.1: commercial launch setup
**Keep ENABLE_LIVE_CHECKOUT=false throughout setup.** No provider secrets in this repository, chat, screenshots or client-side JavaScript. The store sells manual prepaid 30-day passes (₹149 Premium, ₹299 Pro), not recurring live subscriptions.

## 1. Content
The source-bound review bank has individual paper, bilingual text/options, final key, rights and diagram review requirements. Filter **Strongest evidence: recent, text-only** to prioritize publisher-viewer evidence. The launch gate requires at least 100 reviewed non-demo questions; the gate alone does not guarantee the quality, breadth or rights of the corpus. Use the private 100-record launch review shortlist to locate candidates, not as an approval certificate. Withhold any ambiguous answer, transcription or rights issue. Public pricing must match the available exam coverage.

## 2. Email (choose one)
Keep the existing APP_PUBLIC_URL=https://spardhaai-api-pueo.onrender.com. Render Dashboard > spardhaai-api-pueo > Environment:
- Resend: MAIL_PROVIDER=resend, RESEND_API_KEY and SMTP_FROM=your verified sender. A production recipient generally requires an authenticated sender domain; the sandbox address is not a commercial sending solution.
- Alternative: Brevo HTTP API: create a free account, verify your sender in Senders/Domains, obtain a dedicated API key via SMTP & API and set MAIL_PROVIDER=brevo, BREVO_API_KEY and SMTP_FROM (verified sender address, optionally with display name). Brevo may rewrite unauthenticated domains; Gmail/Yahoo domains cannot be authenticated by the owner. Confirm that provider permits sending to other recipients; an owned domain may ultimately be necessary. Never buy a plan by default.
- The application sends at most 80 transactional emails per UTC day across all students (internal conservative cap), chooses one provider and does not fall back to another. It does not promise provider delivery. Links expire after 30 minutes.
- Sign up a separate student test account; request verification, verify link, sign out and test password recovery. Confirm delivery to an independent mailbox (not just owner). Do not enable REQUIRE_VERIFIED_EMAIL until delivery is verified and existing accounts have a path to verify.

## 3. Optional AI
Local RAG, official lookups and calculations already work. For OpenRouter use a dedicated unfunded key with OPENROUTER_API_KEY, or Gemini API free project with no linked billing, GEMINI_API_KEY and GEMINI_FREE_PROJECT_CONFIRMED=true after checking billing. ENABLE_FREE_AI=true, ALLOW_BILLABLE_AI=false, ENABLE_VECTOR_RAG=false. API plans are separate from consumer subscriptions. See FREE-AI.md. Approve eligible public study passages only after checking accuracy and rights. Test student opt-in responses and fallback. External AI is optional, not an excuse to market unsupported access.

## 4. Storage
CI exercises synthetic PostgreSQL backup and restore. This is not a backup of live Neon. In the Neon project, inspect usage, free plan restore window and branch/database; create a separate recovery branch or encrypted off-platform pg_dump backup within the approved free allowance; restore into a separate disposable DB and compare expected counts/access. Never point destructive CI tests at production, share a DATABASE_URL, or overwrite the live branch. Owner verifies retention, backup restore and commercial hosting suitability before BILLING_BACKUP_VERIFIED=true.

## 5. Sandbox payment acceptance
Your existing test credentials were saved under live-named variables temporarily. While mode remains test and live switch false, move them to canonical RAZORPAY_KEY_ID (rzp_test_), RAZORPAY_KEY_SECRET, RAZORPAY_WEBHOOK_SECRET. Set SPARDHAAI_PAYMENT_MODE=test. Test webhook: https://spardhaai-api-pueo.onrender.com/api/billing/webhook. Events payment.captured and refund.processed. Use TEST-only checkout for both plans, with sandbox payment details. Check subscription history, refresh test status, and refund a sandbox payment in the Razorpay TEST dashboard; then refresh status in the app. Confirm full refund revokes corresponding test entitlement. No real funds. Only after actual merchant test verification set RAZORPAY_TEST_FLOW_VERIFIED=true. Automated test scenarios use synthetic keys and simulated provider responses.

## 6. Live Razorpay (owner)
Confirm activation/KYC, bank settlement, permitted business category, merchant fees, website approval, actual customer support and applicable obligations. Review /pricing and /policies (policy version 2026-12-14-v2 includes optional external AI and email processing). Configure:
- RAZORPAY_LIVE_KEY_ID (rzp_live_), RAZORPAY_LIVE_KEY_SECRET, RAZORPAY_LIVE_WEBHOOK_SECRET (different from test). Live webhook: https://spardhaai-api-pueo.onrender.com/api/billing/live/webhook, payment.captured and refund.processed. Configure automatic capture. Do not assume that a single Render outbound IP remains stable; if IP restriction cannot be configured safely, resolve with the provider before launch.
- BILLING_MERCHANT_NAME, BILLING_MERCHANT_ADDRESS, BILLING_SUPPORT_EMAIL (public information, owner-approved).
- SPARDHAAI_PAYMENT_MODE=live (still ENABLE_LIVE_CHECKOUT=false).
- PAYMENT_POLICIES_APPROVED=true only after accepting actual displayed wording; COMMERCIAL_LAUNCH_APPROVED=true only when explicitly authorizing the commercial launch. RAZORPAY_TEST_FLOW_VERIFIED and BILLING_BACKUP_VERIFIED only after real checks.

Open Admin -> Live payment launch readiness. All gates other than the checkout switch must pass. Check verified email student flow. Only with explicit owner launch decision enable ENABLE_LIVE_CHECKOUT=true; observe a real customer purchase and access reconciliation. Do not generate a live charge as a test without authorization. Pause new sales by changing ENABLE_LIVE_CHECKOUT=false; keep live mode and credentials for existing orders, refunds and entitlements.

## Technical verification in this release
Test reconciliation is TEST-only and queries the provider; no payment or refund initiation. Full refunds are recorded durably in the existing audit ledger and cannot be undone by late capture replay. App history distinguishes refunded from captured test orders. Added priority filter/shortfall counters, optional Brevo sender and mail quota, and updated bilingual privacy copy. No new schema tables, no production secrets. Provider acceptance, actual email delivery, content owner approvals and live Neon backup are still separate owner-dependent checks.
