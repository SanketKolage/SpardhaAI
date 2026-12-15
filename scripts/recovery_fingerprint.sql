-- Run separately on the source snapshot and its isolated read-only recovery clone.
-- One SELECT; no data changes, no row-level output. Keep aggregate output private.
-- For comparable values use the same PostgreSQL version, UTC timezone and point in time.
-- Do not execute on a busy production database without operational permission.
SELECT 'account_challenges' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."account_challenges" t) hashed
UNION ALL
SELECT 'account_verifications' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."account_verifications" t) hashed
UNION ALL
SELECT 'attempts' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."attempts" t) hashed
UNION ALL
SELECT 'audits' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."audits" t) hashed
UNION ALL
SELECT 'candidate_approvals' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."candidate_approvals" t) hashed
UNION ALL
SELECT 'candidate_identities' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."candidate_identities" t) hashed
UNION ALL
SELECT 'closed_accounts' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."closed_accounts" t) hashed
UNION ALL
SELECT 'content_candidates' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."content_candidates" t) hashed
UNION ALL
SELECT 'import_pages' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."import_pages" t) hashed
UNION ALL
SELECT 'import_receipts' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."import_receipts" t) hashed
UNION ALL
SELECT 'live_payment_events' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."live_payment_events" t) hashed
UNION ALL
SELECT 'live_payment_orders' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."live_payment_orders" t) hashed
UNION ALL
SELECT 'mock_answers' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."mock_answers" t) hashed
UNION ALL
SELECT 'mock_sessions' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."mock_sessions" t) hashed
UNION ALL
SELECT 'official_feed_items' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."official_feed_items" t) hashed
UNION ALL
SELECT 'official_feed_state' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."official_feed_state" t) hashed
UNION ALL
SELECT 'owner_enrollment' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."owner_enrollment" t) hashed
UNION ALL
SELECT 'payment_events' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."payment_events" t) hashed
UNION ALL
SELECT 'payment_orders' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."payment_orders" t) hashed
UNION ALL
SELECT 'plan_tasks' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."plan_tasks" t) hashed
UNION ALL
SELECT 'practice_submissions' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."practice_submissions" t) hashed
UNION ALL
SELECT 'pyq_publications' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."pyq_publications" t) hashed
UNION ALL
SELECT 'question_media' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."question_media" t) hashed
UNION ALL
SELECT 'questions' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."questions" t) hashed
UNION ALL
SELECT 'rag_embeddings' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."rag_embeddings" t) hashed
UNION ALL
SELECT 'recurring_agreements' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."recurring_agreements" t) hashed
UNION ALL
SELECT 'recurring_charges' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."recurring_charges" t) hashed
UNION ALL
SELECT 'request_windows' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."request_windows" t) hashed
UNION ALL
SELECT 'review_bank_entries' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."review_bank_entries" t) hashed
UNION ALL
SELECT 'review_catalogs' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."review_catalogs" t) hashed
UNION ALL
SELECT 'revoked_sessions' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."revoked_sessions" t) hashed
UNION ALL
SELECT 'sources' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."sources" t) hashed
UNION ALL
SELECT 'subscriptions' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."subscriptions" t) hashed
UNION ALL
SELECT 'users' AS table_name, count(*) AS row_count,
       encode(sha256(convert_to(coalesce(string_agg(digest, '' ORDER BY digest), ''), 'UTF8')), 'hex') AS content_digest
FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS digest FROM public."users" t) hashed
ORDER BY table_name;
