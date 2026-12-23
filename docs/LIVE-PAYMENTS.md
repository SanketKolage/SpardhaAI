# Razorpay live launch runbook — Mentrix monthly subscriptions

Live recurring subscriptions use separate agreement and charge ledgers and merchant
credentials; test-only records cannot become real paid entitlement. Premium is
₹149/month and Pro is ₹299/month. Razorpay renews each plan monthly until canceled.
Cancellation stops future renewals at the cycle end; access remains through the
verified paid period. The legacy one-time live route is disabled by default.
No raw payment card credentials are collected. Refund initiation remains a
merchant Dashboard action, with provider-confirmed refund reconciliation.

## Owner setup (no secrets in chat or GitHub)
1. Activate the merchant account in Razorpay Dashboard, complete KYC and verify
   bank settlement details. Check the actual agreement, gateway fees (including
   any KYC charge or offer terms), permitted business category and payment methods.
2. Review public /pricing and /policies. Set the public merchant legal name,
   address and dedicated support email. Approve the actual policy wording and
   confirm applicable tax, invoice, privacy, consumer and refund obligations.
3. Configure test keys in Render: RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET,
   RAZORPAY_WEBHOOK_SECRET. Test checkout at ₹149/₹299 using provider test mode;
   test capture, duplicate webhook, refresh, refund and access expiry. No real charge.
   Record successful merchant test results before setting RAZORPAY_TEST_FLOW_VERIFIED.
   Test recurring plans are optional. Do not use live keys in the test variables.
   Temporary compatibility: if the canonical test API pair is absent, the
   live-named API slots may contain a `rzp_test_` key and its test secret while
   the actual payment mode is test and ENABLE_LIVE_CHECKOUT is false/unset.
   The test webhook uses the canonical test secret if present, otherwise the
   live-named webhook secret must be the TEST webhook secret. This cannot make
   live credentials ready and never accepts a `rzp_live_` key as a test key.
   Before enabling live mode, move the sandbox credentials to their canonical
   test variables and replace all live-named values with distinct live ones.
4. Configure Resend API key (or supported mail configuration), SMTP_FROM and
   APP_PUBLIC_URL. Verify email delivery to independent student accounts.
5. Confirm production backup/restore under your free infrastructure arrangement.
   Verify/publish at least 100 reviewed question records (the Pro advertised maximum).
   Confirm availability and content rights. Gate checks content count, but doesn't
   independently certify correctness or commercial rights.
6. In Razorpay Dashboard switch to Live Mode to generate live API credentials.
   Create separate live Razorpay Plans: Premium INR 14900 paise, monthly interval 1;
   Pro INR 29900 paise, monthly interval 1. Put their `plan_...` IDs in
   RAZORPAY_LIVE_PREMIUM_PLAN_ID and RAZORPAY_LIVE_PRO_PLAN_ID. The application
   reads each plan and fails closed unless frequency, currency and amount match.
   Configure automatic payment capture; use the live webhook URL
   https://spardhaai-api-pueo.onrender.com/api/billing/live/webhook with a unique
   live webhook secret and events payment.captured, refund.processed,
   subscription.authenticated, subscription.activated, subscription.charged,
   subscription.cancelled, subscription.completed, subscription.halted,
   subscription.pending, subscription.paused and subscription.resumed.
   Test-mode webhook stays /api/billing/webhook. Use different secrets.
7. Set owner-controlled settings in **Render service → Environment**, not code,
   logs, browser chat or client JS:

   SPARDHAAI_PAYMENT_MODE=live
   RAZORPAY_LIVE_KEY_ID=rzp_live_...
   RAZORPAY_LIVE_KEY_SECRET=<provider secret>
   RAZORPAY_LIVE_WEBHOOK_SECRET=<unique live webhook secret>
   RAZORPAY_LIVE_PREMIUM_PLAN_ID=plan_<live premium monthly plan>
   RAZORPAY_LIVE_PRO_PLAN_ID=plan_<live pro monthly plan>
   LIVE_SUBSCRIPTION_TOTAL_COUNT=120
   BILLING_MERCHANT_NAME=<public legal merchant name>
   BILLING_MERCHANT_ADDRESS=<public business contact address>
   BILLING_SUPPORT_EMAIL=<public support mailbox>
   PAYMENT_POLICIES_APPROVED=true
   COMMERCIAL_LAUNCH_APPROVED=true
   RAZORPAY_TEST_FLOW_VERIFIED=true
   BILLING_BACKUP_VERIFIED=true
   ENABLE_LIVE_CHECKOUT=false

   All flags start unset/false; only set to true after the corresponding task
   is actually done. In Admin → Live payment launch readiness confirm checks.
   Finally explicitly enable ENABLE_LIVE_CHECKOUT=true only when prepared
   to accept real customer money. It is the emergency purchase kill switch.
   Keep ENABLE_LEGACY_LIVE_PREPAID unset or false. Always leave mode live and reconciliation credentials configured after
   any live sale; switching off new sales does not disable payment/refund
   reconciliation or revoke purchased access.
8. After explicit owner activation, observe the first real customer payment
   in both Razorpay and application logs. Confirm amount, captured status,
   access dates and settlement. Do not run a real charge automatically.

## Database deployment
The existing-schema guard remains enabled. Only the two new billing tables may be
created together after successful verification of the existing schema. A partial
ledger or any missing prior table fails startup rather than silently recreating it.

## Recovery and refunds
Students see each order's payment and access status and can refresh directly
from Razorpay if the callback/webhook was missed. They should not pay again
until checking existing orders. Owner sees live orders in the admin panel.
Full refunds revoke only the corresponding grant, not other paid grants.
Partial refunds are recorded while retaining the grant. Late stale captured
events cannot undo an already confirmed refund. If a preceding grant is
refunded, a separately purchased queued grant retains its originally recorded
start/end; owner support must resolve any gap. Accounts closed before captured
payment are flagged for support review, not silently granted access.

## Limits
Recurring live debits require actual merchant activation, plan configuration,
settlement, email delivery and provider test checkout. These remain owner/credential-dependent.
A code regression with mocked Razorpay is not merchant acceptance testing.
Free infrastructure can sleep and has quotas; monitor delivery and backups.
Confirm commercial use and capacity before launch. No payment credentials,
billing identity or personal documents belong in GitHub.

## 0.14.11 preflight (no live charge)
The Admin launch panel now requires canonical, separate test credentials, a read-only Razorpay API probe using the current live credentials, and RAZORPAY_LIVE_WEBHOOK_CONFIGURED=true (owner attestation of actual live webhook configuration). The authenticated probe uses only GET /v1/orders?count=1, never creates or captures any payment, and returns no order data. Successful check is stored as a credential-bound HMAC audit record; a changed key or webhook secret invalidates the result. It verifies API access, not webhook delivery or ability to settle funds. Keep checkout disabled until every launch gate is true apart from the checkout switch. Test and live key/secret and webhook secret values must be different. Test flow and backup flags are owner attestations of actual verified results; never set them simply to make the gate green.
