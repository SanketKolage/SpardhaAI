"""Private progress and personalized learning home using shared practice history."""
from datetime import datetime, timedelta
from fastapi import Depends, Query
from .main import app, current_user, db_session, Attempt, Question, User, admin
from .coach import bank_for, state
from .engagement_logic import study_progress, india_date, MAX_HISTORY, HISTORY_DAYS
from .daily_logic import india_day

@app.get('/api/study/home')
def study_home(exam: str = Query('All MPSC', max_length=64), u=Depends(current_user), db=Depends(db_session)):
    now = datetime.utcnow()
    # A private, bounded summary. Unreviewed, demo and generated items cannot earn XP.
    bank = bank_for(db, 'All MPSC')
    ids = bank.with_entities(Question.id).statement
    rows = (db.query(Attempt.question_id,Attempt.correct,Attempt.created_at)
            .filter(Attempt.user_id==u.id,Attempt.question_id.in_(ids),
                    Attempt.created_at >= now-timedelta(days=HISTORY_DAYS+1))
            .order_by(Attempt.created_at.desc(),Attempt.id.desc()).limit(MAX_HISTORY+1).all())
    p = study_progress(rows[:MAX_HISTORY],now,len(rows)>MAX_HISTORY)
    available, subjects, due, unseen = state(db,u.id,exam)
    p.update(exam=exam,available=len(available),due=len(due),unseen=len(unseen),
             focus=next((s['subject'] for s in subjects if s['status'] in ('needs_attention','developing')),None),
             mode='rule_based',recommendation='mixed' if (due or unseen) else 'caught_up')
    return p

@app.get('/api/admin/study-engagement')
def cohort(u=Depends(admin),db=Depends(db_session)):
    """Bounded, aggregate-only cohort observations (not tracking or ad analytics)."""
    now=datetime.utcnow();today=india_date(now)
    users=db.query(User.id,User.created_at).filter(User.created_at>=now-timedelta(days=61),User.is_admin.is_(False)).order_by(User.created_at.desc(),User.id.desc()).limit(1001).all()
    cohort_size=len(users[:1000]);user_ids={uid:india_date(at) for uid,at in users[:1000]}
    eligible=bank_for(db,'All MPSC').with_entities(Question.id).statement
    rows=(db.query(Attempt.user_id,Attempt.created_at).filter(Attempt.user_id.in_(user_ids),Attempt.question_id.in_(eligible),
      Attempt.created_at>=now-timedelta(days=62)).order_by(Attempt.created_at.desc(),Attempt.id.desc()).limit(20001).all()) if user_ids else []
    active={}
    for uid,at in rows[:20000]:active.setdefault(uid,set()).add(india_date(at))
    activated=sum(any(d>=date for d in active.get(uid,())) for uid,date in user_ids.items())
    metrics={}
    for n in (1,7,30):
        mature={uid:date for uid,date in user_ids.items() if (today-date).days>n}
        metrics[str(n)]={'eligible':len(mature),'returned':sum(date+timedelta(days=n) in active.get(uid,()) for uid,date in mature.items())}
    return {'cohort_accounts':cohort_size,'activated':activated,'retention':metrics,
            'truncated':len(users)>1000 or len(rows)>20000,'window_days':61,'mode':'reviewed_practice_only'}
