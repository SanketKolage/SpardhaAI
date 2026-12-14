import unittest
from datetime import datetime, timezone
from app.daily_logic import india_day, daily_ids, make_token, read_token, revision


class DailyLogicTests(unittest.TestCase):
    def test_ist_midnight(self):
        self.assertEqual(india_day(datetime(2026, 12, 14, 18, 29, tzinfo=timezone.utc)), '2026-12-14')
        self.assertEqual(india_day(datetime(2026, 12, 14, 18, 30, tzinfo=timezone.utc)), '2026-12-15')

    def test_selection_deterministic_and_unique(self):
        ids = list(range(1, 100))
        a = daily_ids('2026-12-14', ids)
        self.assertEqual(a, daily_ids('2026-12-14', ids[::-1] + a))
        self.assertEqual(len(set(a)), 3)
        self.assertNotEqual(a, daily_ids('2026-12-15', ids))
        self.assertEqual(daily_ids('2026-12-14', [1, 1]), [1])

    def test_token_integrity_and_expiry(self):
        rev = revision(['example'])
        token = make_token('test-secret', '2026-12-14', [1, 2], rev)
        self.assertEqual(read_token('test-secret', token, '2026-12-14'), ([1, 2], rev))
        for modified, key, date in [(token[:-1] + ('a' if token[-1] != 'a' else 'b'), 'test-secret', '2026-12-14'),
                                    (token, 'different-key', '2026-12-14'),
                                    (token, 'test-secret', '2026-12-15'),
                                    ('bad', 'test-secret', '2026-12-14')]:
            with self.subTest(token_shape=len(modified), date=date), self.assertRaises(ValueError):
                read_token(key, modified, date)

    def test_invalid_signed_payload(self):
        rev = revision(['example'])
        for ids in ([], [1, 1], [0], [True], [1, 2, 3, 4]):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                read_token('test', make_token('test', '2026-12-14', ids, rev), '2026-12-14')

    def test_revision_reflects_changes(self):
        self.assertNotEqual(revision(['question', 0]), revision(['question', 1]))
