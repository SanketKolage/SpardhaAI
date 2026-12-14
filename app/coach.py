"""Authenticated, account-scoped adaptive coach with no external API calls."""
from datetime import datetime
from fastapi import Depends, Query
from .main import app, current_user, db_session, Question, Attempt, public_question
from .features import eligible
from .entitlements import limits_for
from .coach_logic import summary, select

DEMO = ('Original illustrative sample; not official', 'Archived illustrative sample')
HISTORY_LIMIT = 10000


def bank_for(db, exam):
    return eligible(db, exam=exam, origin='reviewed').filter(~Question.source.in_(DEMO))


def state(db, uid, exam):
    query = bank_for(db, exam)
    bank = dict(query.with_entities(Question.id, Question.subject).all())
    attempts = (db.query(Attempt.question_id, Attempt.correct, Attempt.created_at)
                .filter(Attempt.user_id == uid, Attempt.question_id.in_(query.with_entities(Question.id).statement))
                .order_by(Attempt.created_at.desc(), Attempt.id.desc()).limit(HISTORY_LIMIT).all()) if bank else []
    rows, due, unseen = summary(bank, attempts, datetime.utcnow())
    return bank, rows, due, unseen


@app.get('/api/coach/overview')
def overview(exam: str = Query('All MPSC', max_length=64), u=Depends(current_user), db=Depends(db_session)):
    bank, rows, due, unseen = state(db, u.id, exam)
    return {'exam':exam, 'available':len(bank), 'attempted':len(bank)-len(unseen),
            'due':len(due), 'unseen':len(unseen), 'subjects':rows,
            'focus':next((r['subject'] for r in rows if r['status'] in ('needs_attention','developing')), None),
            'mode':'rule_based', 'history_limit':HISTORY_LIMIT}


@app.get('/api/coach/session')
def session(exam: str = Query('All MPSC',max_length=64), count: int = Query(10, ge=1,le=20),
            mode: str = Query('mixed',pattern='^(mixed|revision)$'), u=Depends(current_user), db=Depends(db_session)):
    bank, rows, due, unseen = state(db, u.id, exam)
    count = min(count, limits_for(db,u.id)['practice_questions'])
    selected = select(bank, rows, due, unseen, count, mode)
    ids = [qid for qid,_ in selected]
    pool = {q.id:q for q in bank_for(db,exam).filter(Question.id.in_(ids)).all()}
    questions = [dict(public_question(pool[qid]), coach_reason=reason) for qid, reason in selected if qid in pool]
    return {'questions':questions, 'mode':'rule_based',
            'mix':{'revision':sum(q['coach_reason']=='revision' for q in questions),
                   'new':sum(q['coach_reason']=='new' for q in questions)}}
