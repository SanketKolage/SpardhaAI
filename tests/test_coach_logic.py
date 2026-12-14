import unittest
from datetime import datetime, timedelta
from app.coach_logic import summary, select


class CoachLogicTests(unittest.TestCase):
    now = datetime(2026, 12, 14, 7)

    def test_cold_start_is_balanced(self):
        bank = {1:'History', 2:'History',3:'History',4:'Polity',5:'Polity',6:'Science'}
        rows,due,new=summary(bank,[],self.now)
        self.assertEqual(due,[])
        self.assertTrue(all(r['accuracy'] is None and r['status']=='low_evidence' for r in rows))
        selected=select(bank,rows,due,new,3)
        self.assertEqual({bank[i] for i,_ in selected},{'History','Polity','Science'})
        self.assertTrue(all(reason=='new' for _,reason in selected))

    def test_incorrect_immediate_latest_distinct_accuracy(self):
        bank={1:'Polity',2:'Polity',3:'Polity',4:'Science'}
        attempts=[(1,False,self.now),(2,False,self.now),(3,False,self.now),(1,True,self.now-timedelta(days=1))]
        rows,due,new=summary(bank,attempts,self.now)
        self.assertEqual(rows[0]['attempted'],3)
        self.assertEqual(rows[0]['accuracy'],0)
        self.assertEqual(rows[0]['status'],'needs_attention')
        self.assertEqual(set(due),{1,2,3})
        self.assertEqual(new,[4])

    def test_intervals_and_same_day_repeats(self):
        bank={1:'Math',2:'Math',3:'Math'}
        last=self.now-timedelta(days=2)
        attempts=[(1,True,last),(2,True,last),(3,True,last),
                  (1,True,last-timedelta(minutes=1)),(2,True,last-timedelta(days=1)),(3,False,last-timedelta(days=1))]
        _,due,new=summary(bank,attempts,self.now)
        self.assertEqual(set(due),{1,3}) # q2 correct on two days -> review in 3 days
        self.assertEqual(new,[])

    def test_revision_and_mixed_never_repeat_questions(self):
        bank={i:'Math' for i in range(1,8)}
        rows,due,new=summary(bank,[(i,False,self.now) for i in range(1,5)],self.now)
        chosen=select(bank,rows,due,new,5)
        self.assertEqual(len(set(i for i,_ in chosen)),5)
        self.assertEqual(sum(r=='revision' for _,r in chosen),3)
        self.assertEqual(len(select(bank,rows,due,new,10,'revision')),4)

    def test_caught_up(self):
        bank={1:'History'}
        rows,due,new=summary(bank,[(1,True,self.now)],self.now)
        self.assertEqual(select(bank,rows,due,new,10),[])
        self.assertEqual(rows[0]['accuracy'],100)
        self.assertEqual(rows[0]['status'],'low_evidence')
