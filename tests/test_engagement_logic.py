import unittest
from datetime import datetime,timedelta
from app.engagement_logic import study_progress

class StudyProgressTests(unittest.TestCase):
    def test_ist_boundary_duplicate_xp_and_rest_day(self):
        now=datetime(2026,12,15,20,0) # 16 Dec IST
        rows=[(1,True,datetime(2026,12,15,18,29)),(1,True,datetime(2026,12,15,18,29)),
              (1,True,datetime(2026,12,15,18,30)),(2,False,datetime(2026,12,14,19,0))]
        p=study_progress(rows,now)
        self.assertEqual(p['date'],'2026-12-16')
        self.assertEqual(p['today_distinct'],1)
        self.assertEqual(p['weekly_days'],2)
        self.assertEqual(p['streak'],2)
        self.assertEqual(p['xp'],15)
        self.assertEqual(p['distinct_questions'],2)
    def test_future_history_bounds_daily_cap_and_streak(self):
        now=datetime(2026,12,15,12)
        rows=[(i,True,now-timedelta(days=1)) for i in range(28)]
        rows += [(99,True,now+timedelta(days=1)),(99,True,now-timedelta(days=400))]
        p=study_progress(rows,now,True)
        self.assertEqual(p['streak'],1)
        self.assertEqual(p['xp'],100)
        self.assertEqual(p['distinct_questions'],28)
        self.assertEqual(p['today_distinct'],0)
        self.assertIn('twenty_questions',p['badges'])
        self.assertTrue(p['history_truncated'])
    def test_empty_and_weekly_flexible_goal(self):
        now=datetime(2026,12,15,12)
        self.assertEqual(study_progress([],now)['xp'],0)
        p=study_progress([(i,True,now-timedelta(days=i)) for i in (0,1,3,4,6)],now)
        self.assertEqual(p['weekly_days'],5)
        self.assertEqual(p['streak'],2)
        self.assertIn('week_routine',p['badges'])
