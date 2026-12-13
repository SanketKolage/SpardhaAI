# Operations and commercial launch controls (0.9)

## Release and database
- The existing Render service hosts frontend and API together on the free plan. No paid resource provisioning or live payments.
- Database schema is additive: the new request-window, closed-account, candidate identity and candidate approval tables are created if absent. Existing tables/records are not dropped on production startup. Admin > Operational readiness checks all expected tables and columns. A versioned migration is required before future destructive or column migrations.
- GitHub Actions runs the entire API suite against a disposable SQLite DB and PostgreSQL 16, a local Chromium workflow, and a synthetic PostgreSQL dump/restore drill with concurrent reads. The drill does not read production data or prove a capacity SLA.
- Never run the test suite against production. Test URL is accepted only for localhost database spardhaai_test. The drill accepts only spardhaai_test and spardhaai_restore locally.
- The current free Render PostgreSQL instance was reported available with expiry **11 January 2027**. Owner needs to arrange a durable database before expiry and authorize any resource creation/migration cost. Do not extend or upgrade it silently.

## Backup and migration operator procedure
1. In a trusted operator environment with PostgreSQL's matching client tools, configure the source connection using a secure password file or secret manager. No connection strings/contents in Git, chat, shell history or public artifacts.
2. Use pg_dump with custom format, a restricted output path, and --no-owner --no-acl. Encrypt at rest with an owner-managed key. Ensure the backup retention and deletion process is owner-approved. Never attach a real production backup to this repository or CI.
3. Restore into a separate empty database, never the existing database: pg_restore --exit-on-error --no-owner --no-acl -d [empty restore database] [secured backup]. Validate schema, user/attempt/mock/source/candidate/subscription counts and a synthetic isolated account workflow. Verify owner authorized access; never print personal rows.
4. For an approved production migration, pause writes, take a new final backup, test/restore, compare aggregate counts, update DATABASE_URL via Render secrets, verify health and owner sign-in, then resume. Keep old database only as permitted by the owner retention policy.
5. Rollback application code to the previous compatible commit if required; additive tables remain. Rollback does not reverse data edits. Database restore is a separate owner-approved operation.

The automation exercises actual PostgreSQL dump/restore of synthetic data in CI. It does not make or store a private production backup.

## Security, privacy and subscriptions
- Shared SQL rate counters with HMAC-derived identifiers; atomic upsert, bounded windows, login per-email throttle, no raw IP/email/token stored by the limiter. Access tokens are subject-based and invalidated on password change or closure. API validation errors do not echo input values.
- Admin operations are role-gated. Owner-only question approval requires paper, bilingual text/options, official answer key and rights attestation; mirror or compilation keys are not official merely because they match.
- Student data export is authenticated and re-authorized with the current password. It includes only the user's profile, learning records, mock answers and pseudonymous test billing history. Online export has a 10,000-row-per-category bound. No payment instrument details, raw auth tokens, hashes or recovery codes are returned.
- Account closure re-authenticates, blocks admins and outstanding test renewal agreements, removes personal learning records and replaces name/email/password with an anonymous label/random credential. The user cannot sign in with the closed account. Pseudonymized test ledger, closure marker and authorized backups are retained under the owner's retention policy. Actual production privacy/retention notice, contact and terms require owner/legal approval.
- Payment endpoints verify test provider mode, server price/currency/order identifier, signature and capture. Recurring and refunds are tested using mocked provider responses; no actual external test payment can be claimed without owner test credentials. Closed accounts never receive new entitlements. Live keys remain forbidden.
- Current affairs and notifications use official-source refresh and honesty about cache errors; the free web service runs refresh while awake, not an always-on SLA. No fake content or paid cron.

## Monitoring and incident handling
Use Render deployment and runtime logs/health endpoint. Admin operations panel shows database schema and type, admin count, live feed freshness/errors, and payment mode. If a health check fails, inspect build/runtime without exposing secrets. Use the last known-good commit and the backup procedure for recovery. External email, AI and test payment configuration require owner-provided secrets in the hosting secret manager. Gradual load testing beyond the isolated CI drill should be approved for the real service; free hosting cannot promise commercial availability.
