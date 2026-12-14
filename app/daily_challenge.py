"""Public 3-question challenge, drawn only from owner-reviewed non-demo content."""
import json
from fastapi import Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StrictInt
from .main import app, db_session, Question, ROOT, SECRET_KEY
from .daily_logic import india_day, daily_ids, make_token, read_token, revision
from .question_generation import PREFIX

DEMO = ('Original illustrative sample; not official', 'Archived illustrative sample')


def eligible(db):
    return db.query(Question).filter(Question.reviewed.is_(True),
                                     ~Question.source.in_(DEMO),
                                     ~Question.source.startswith(PREFIX),
                                     ~Question.media.has())


def valid(q):
    try:
        opt = json.loads(q.options)
        return (isinstance(opt, list) and len(opt) == 4 and all(isinstance(x, str) and x.strip() for x in opt)
                and 0 <= q.correct < 4 and q.en.strip() and q.mr.strip() and q.explanation_en.strip() and q.explanation_mr.strip())
    except (TypeError, ValueError, AttributeError):
        return False


def version(rows):
    return revision([[q.id, q.en, q.mr, q.options, q.correct, q.explanation_en, q.explanation_mr, q.source] for q in rows])


def question(q):
    return {'id': q.id, 'en': q.en, 'mr': q.mr, 'options': json.loads(q.options),
            'subject': q.subject, 'exam': q.exam}


@app.get('/daily', include_in_schema=False)
def daily_page():
    return FileResponse(ROOT / 'static' / 'daily.html', headers={'Cache-Control': 'no-cache'})


@app.get('/api/daily/challenge')
def challenge(db=Depends(db_session)):
    day = india_day()
    # Rank only approved candidates; exclude diagrams and generated/demo items.
    candidates = daily_ids(day, (i for (i,) in eligible(db).with_entities(Question.id).all()), count=12)
    pool = {q.id: q for q in eligible(db).filter(Question.id.in_(candidates)).all() if valid(q)}
    ids = [i for i in candidates if i in pool][:3]
    if not ids:
        return {'date': day, 'questions': [], 'token': None}
    qs = [pool[i] for i in ids]
    return {'date': day, 'questions': [question(q) for q in qs],
            'token': make_token(SECRET_KEY, day, ids, version(qs))}


class Submission(BaseModel):
    token: str = Field(min_length=10, max_length=512)
    answers: list[StrictInt] = Field(min_length=1, max_length=3)


@app.post('/api/daily/grade')
def grade(v: Submission, db=Depends(db_session)):
    day = india_day()
    try:
        ids, rev = read_token(SECRET_KEY, v.token, day)
    except ValueError:
        raise HTTPException(409, 'Challenge expired or changed; reload and try again')
    if len(v.answers) != len(ids) or any(not 0 <= a <= 3 for a in v.answers):
        raise HTTPException(422, 'Select one answer for every question')
    pool = {q.id: q for q in eligible(db).filter(Question.id.in_(ids)).all() if valid(q)}
    if any(i not in pool for i in ids):
        raise HTTPException(409, 'A question was updated; reload the challenge')
    qs = [pool[i] for i in ids]
    if version(qs) != rev:
        raise HTTPException(409, 'A question was updated; reload the challenge')
    results = [{**question(q), 'selected': a, 'correct_index': q.correct, 'correct': a == q.correct,
                'explanation_en': q.explanation_en, 'explanation_mr': q.explanation_mr,
                'source': q.source} for q, a in zip(qs, v.answers)]
    return {'date': day, 'score': sum(r['correct'] for r in results), 'total': len(results), 'results': results}
