# Private evidence backfill and source-checked preparation (0.11.0)
 
Existing OCR candidates must be matched to immutable structured evidence before approval.
The evidence endpoint binds source, page, question number and SHA-256 of the existing
OCR text to the published-document identity. It never authenticates a PDF on its own:
the evidence manifest must be prepared by verifying actual publisher document bytes and
answer-key rows separately. Distinguish exact publisher pair, official-key-only,
mirror suggestion and missing final key. Existing candidate imports remain idempotent.

In Admin > PYQ source quality and review queue, select a private evidence JSON
manifest (`records` array) and click Attach evidence privately. Batches of 50 are
transactional, resumable and idempotent. The source-checked preparation JSON manifest
uses the same existing reference and text digest, explicit visual and key-row checks, and
the bilingual question object. Batches of 25 require exact publisher-pair evidence,
matching exam and final-key option. Both actions leave all questions private.

Use individual OCR-source approval only after checking the paper, both languages and
all four options, final official key and commercial rights. An exact publisher-pair
approval must match the recorded official key URL and selected option. Never equate
OCR, document matching or generation with full verification.
Existing PDFs, user data, manifests and verification results are not committed to GitHub.

## Legacy archive catch-up (0.11.1)
Older imported items can be referenced by their original normalized candidate
fingerprint, instead of a later reference ID. The source/page/text digest must
still match; the evidence identity is `legacy:<first 48 fingerprint characters>`.
Legacy fingerprint attachment cannot claim publisher-byte matching. The
`supplied_key_row_correspondence_ocr_pending` status denotes only an existing
supplied-paper/page/number locator and supplied final-key row match whose
publisher viewer was previously checked. It does not imply verified OCR.
Use optional `skip_published:true` only for an evidence migration: any already
published question is left completely unchanged and counted separately.
Duplicate text and ambiguous source locator flags are reported, not silently
deleted or treated as confirmed duplicate official questions.
