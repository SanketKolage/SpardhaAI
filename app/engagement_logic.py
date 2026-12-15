"""Account study habits derived from actual reviewed attempts, not client claims."""
from collections import defaultdict
from datetime import timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
MAX_HISTORY = 10000
HISTORY_DAYS = 365
DAILY_GOAL = 5
WEEKLY_GOAL = 5


def india_date(at):
    return (at.replace(tzinfo=timezone.utc) if at.tzinfo is None else at).astimezone(IST).date()


def study_progress(attempts, now, truncated=False):
    """Rows are (question ID, correct, UTC timestamp), only from eligible bank."""
    today = india_date(now)
    first = today - timedelta(days=HISTORY_DAYS-1)
    by_day = defaultdict(set)
    questions = set()
    for qid, _, at in attempts:
        day = india_date(at)
        if first <= day <= today:
            by_day[day].add(qid)
            questions.add(qid)
    days = set(by_day)
    current = 0
    # Today remains open; no reminder pressure before midnight.
    cursor = today if today in days else today-timedelta(days=1)
    while cursor in days:
        current += 1
        cursor -= timedelta(days=1)
    best = running = 0
    prev = None
    for day in sorted(days):
        running = running+1 if prev and (day-prev).days == 1 else 1
        best = max(best, running)
        prev = day
    weekly = [{'date':(today-timedelta(days=i)).isoformat(),
               'distinct_questions':len(by_day.get(today-timedelta(days=i),set()))} for i in range(6,-1,-1)]
    weekly_days = sum(row['distinct_questions'] > 0 for row in weekly)
    xp = 5*sum(min(20,len(ids)) for ids in by_day.values())
    return {
        'date':today.isoformat(),'today_distinct':len(by_day.get(today,set())),
        'daily_goal':DAILY_GOAL,'weekly_goal':WEEKLY_GOAL,'weekly_days':weekly_days,
        'weekly':weekly,'streak':current,'best_streak':best,'xp':xp,
        'distinct_questions':len(questions),'study_days':len(days),
        'badges':[key for key,done in [('first_practice',bool(days)),('week_routine',weekly_days>=5),
                   ('twenty_questions',len(questions)>=20),('hundred_questions',len(questions)>=100),
                   ('seven_days',best>=7)] if done],
        'history_days':HISTORY_DAYS,'history_limit':MAX_HISTORY,'history_truncated':truncated,
    }
