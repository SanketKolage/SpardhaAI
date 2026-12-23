# SpardhaAI 0.9 — owner launch checklist

## Application features
- Independent FastAPI/SQLAlchemy application and bilingual responsive frontend, deployed via the connected Render service. GitHub Actions runs API regression and Chromium smoke tests.
- Student auth, student-isolated practice/attempts, mock tests, analytics, planner, admin moderation, official-updates feed with freshness/error information.
- CPU-only hybrid retrieval (BM25 + hashed character-vector ranking), exact reviewed question retrieval and bounded arithmetic. This is an extractive tutor, not an offline generative LLM. Diagram questions are excluded from text-only answer retrieval. Remote Gemini/OpenAI/embeddings remain explicit opt-in and may cost money.
- Test-mode Razorpay orders, signed webhook/capture checks, recurring test subscription lifecycle and server-enforced plan entitlements. No live payments. Free/Premium/Pro limits are respectively 20/60/100 questions per session, 2/5/15 mocks per day and 5/30/80 tutor questions per day, reset at midnight IST.
- Reviewed questions are the default. Illustrative content is separate and opt-in. The existence of a draft, hash, or answer-key match does not make it reviewed.

## Review prepared MPSC content (owner only)
The batch-32 private checkpoint contains 700 slots for seven Group B/C or Group C Set A papers (2018, 2019, 2021–2025). 683 source-matched records (673 text, 10 diagrams) are ready for owner review: 491 direct publisher-viewer matches and 192 supplied/mirror-only matches. 16 cancelled and one defective source item are excluded. These counts are private preparation, not live publication. The private hash-only catalog is delivered separately and installed through the authenticated admin UI; the public repository contains neither catalog nor transcriptions nor images. A separate batch-33 private import package contains 8,430 Talathi drafts across 127 source files and 1,236 withheld groups. 2,461 printed compilation answer suggestions are explicitly unverified; no actual official final options are inferred. Use Candidate question review, import at most 1,500 rows at a time, convert after source/bilingual correction and then use the separate official-key approval workflow. The manifest remains private. See [operations](OPERATIONS.md).

1. Independently verify the owner's identity and grant admin through a trusted server shell: `python -m app.manage EMAIL --verified-owner`. Never promote an account solely on a supplied email.
2. Extract the private review ZIP; sign in as admin and open Admin → Source-bound MPSC review bank. Install the private `mpsc_review_catalog.json` first, then select only the 28 `review-bank-NN.json` files (not the manifest). Batches are atomic and resumable; duplicates are skipped. Do not share the private archive publicly.
3. Compare each paper and booklet, all four Marathi/English choices and stem, the final key, and diagram (where present). Confirm permitted commercial usage. For mirror-only evidence, independently locate and enter the official MPSC document URL. The UI requires explicit checks; no bulk approval. Mistakes stay private; previously published items can be withdrawn.
4. After approval, the reviewed question is included in year-specific practice/mock tests. The answer key is not an explanation; no reasoning is invented. For textual corrections, regenerate a corrected packet and versioned catalog after rechecking evidence rather than editing a pinned question.

Offline regeneration: `python scripts/prepare_review_bank.py /private/SpardhaAI-batch32-checkpoint.zip /private/new-review-bank --catalog /private/mpsc_review_catalog.json`. This fails if the pinned catalog does not match. It does not touch a database.

## Launch gates (not approved)
- [ ] Owner completes content review and confirms redistribution rights; exam coverage must match advertised scope.
- [ ] Check durable PostgreSQL, expiry/retention, backup and restoration, migration procedure and production capacity. Free hosting may sleep and free databases may expire; do not promise uptime or unlimited concurrent students.
- [ ] Verified transactional email sender and account-recovery delivery test; configure `RESEND_API_KEY`, `SMTP_FROM`, HTTPS `APP_PUBLIC_URL`. Enable `REQUIRE_VERIFIED_EMAIL=true` only after successful email delivery and user-access migration.
- [ ] Independently confirm owner account access and audit administrators, security and privacy (including consent, deletion, retention), accessibility, terms and refund policy.
- [ ] Owner explicitly approves any external generative AI provider and cost controls. Local extractive tutor works with verified content without API keys; paid inference is not enabled by this release.
- [ ] Razorpay test credentials/webhook/plan IDs configured via secret manager; run actual test checkout, renew, cancel and refund. Owner approval, compliant policies, merchant onboarding and a separately reviewed live-payment release are required before charging money. Never substitute live keys.
- [ ] Confirm official news sources, timestamps and refresh logs. Refresh starts at startup and runs while the free web service is awake; continuous delivery is not guaranteed without an always-on scheduler.
- [ ] Confirm production capacity and backup/restore retention with the owner. Isolated regression and PostgreSQL backup/restore tests are automated; these are not an independent penetration test or production capacity SLA.

Admin → Launch readiness shows actual staged/published counts, database type, email configuration, checkout and AI settings. It deliberately never claims commercial launch approval. No owner credentials, PDFs, private data, or production secrets belong in GitHub.
