"""Review-gated content intelligence. No new schema or external AI credentials needed."""
import asyncio
import json
import logging
import os
import random
from collections import Counter
from datetime import datetime,timedelta
from types import SimpleNamespace
from typing import Literal
from fastapi import Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import func,Integer,cast
from .main import app, db_session, admin, current_user, User, Question, Audit, Attempt, SessionLocal, public_question
from .review_bank import ReviewBankEntry
from .candidate_review import CandidateApproval
from .pyq import PYQPublication
from .official_feeds import OfficialItem,FeedState,valid_url
from .local_rag import rank,citation
from . import live_knowledge as live
from .question_generation import PREFIX,TOPICS,build,choose_topic,detect_topics,fingerprint,generated,geography_drafts

GENERATED_FILTER=Question.source.startswith(PREFIX)
EXAMS=('All MPSC','Rajyaseva','Group B','Group C','Group B/C','Talathi','Police Bharti','ZP','Forest Guard')
def exam_filter(q,exam):
    if exam!='All MPSC':
        q=q.filter(Question.exam.in_([exam,'All MPSC']+(['Group B/C'] if exam in ('Group B','Group C') else [])))
    return q

def patterns(db,exam='All MPSC'):
    # Actual evidence-bound records only; generic reviewed samples and generated
    # records cannot inflate PYQ statistics. A question may occur in multiple
    # provenance tables, so deduplicate by question id.
    year_by_id={}
    for qid,y in db.query(ReviewBankEntry.question_id,ReviewBankEntry.year):year_by_id[qid]=y
    for qid,y in db.query(CandidateApproval.question_id,CandidateApproval.year):year_by_id[qid]=y
    import re
    for qid,paper in db.query(PYQPublication.question_id,PYQPublication.paper):
        m=re.search(r'(?<!\d)(20\d{2})(?!\d)',paper)
        year_by_id.setdefault(qid,m.group(1) if m else 'Unknown')
    by_status={k:{'count':0,'years':Counter(),'subjects':Counter(),'exams':Counter(),'topics':Counter()} for k in ('reviewed','pending')}
    if year_by_id:
        query=exam_filter(db.query(Question.id,Question.subject,Question.exam,Question.en,Question.mr,Question.reviewed).filter(Question.id.in_(list(year_by_id)),~GENERATED_FILTER),exam)
        for qid,subject,qexam,en,mr,reviewed in query.yield_per(100):
            row=by_status['reviewed' if reviewed else 'pending']
            row['count']+=1;row['years'][year_by_id[qid]]+=1;row['subjects'][subject]+=1;row['exams'][qexam]+=1
            topic=detect_topics(en,mr) if any(x in subject.casefold() for x in ('math','reason','aptitude','गणित','बुद्धिमत्ता')) else None
            if topic:row['topics'][topic]+=1
    return {k:{**v,'topics':dict(v['topics']),'years':dict(v['years']),'subjects':dict(v['subjects']),'exams':dict(v['exams'])} for k,v in by_status.items()}

def feed_lookup(query,language,db):
    """Search recent, timestamped official headlines; never invent events."""
    s=query.casefold()
    if not any(term in s for term in ('current affairs','latest','recent','today','news','notification','mpsc exam','चालू घडामोड','आज','ताज्या','अधिसूचना','जाहिरात','परीक्षेची सूचना')):
        return None
    mpsc=any(term in s for term in ('mpsc','एमपीएससी','महाराष्ट्र लोकसेवा','notification','अधिसूचना','जाहिरात'))
    feed='mpsc' if mpsc else 'pib'
    state=db.get(FeedState,feed)
    items=db.query(OfficialItem).filter_by(feed=feed).filter(OfficialItem.published>=datetime.utcnow()-timedelta(days=30)).order_by(OfficialItem.published.desc()).limit(60).all()
    hosts={'t.me'} if mpsc else {'pib.gov.in','www.pib.gov.in'}
    items=[i for i in items if valid_url(i.url,hosts)]
    if not items:return None
    # Generic requests for latest updates use chronological results. A focused
    # request must match actual headline concepts, not just the source name.
    generic={'latest','latest news','latest current affairs','current affairs','today news','mpsc notification','mpsc notifications','latest mpsc notifications','चालू घडामोडी','आजच्या बातम्या','ताज्या घडामोडी','एमपीएससी अधिसूचना'}
    clean=' '.join(s.rstrip('?!।.').split())
    if clean not in generic:
        docs=[SimpleNamespace(id=i.id,title=i.title,body=i.title,url=i.url,kind='official_headline',source_reference=i.published.date().isoformat()) for i in items]
        hits=rank(query,docs,limit=3)
        if not hits:return None
        ids={h.doc.id for h in hits};items=[i for i in items if i.id in ids][:3]
    else:items=items[:3]
    # Feed state may be stale if free hosting sleeps. The response is not
    # described as current when last successful check is older than 24h.
    stale=not state or bool(state.error) or not state.success or datetime.utcnow()-state.success>timedelta(hours=24)
    mr=language=='mr'
    intro=('साठवलेले जुने अधिकृत मथळे; नवीन माहितीची हमी नाही.' if stale else 'अधिकृत फीडमधील मथळे (मूळ भाषेत):') if mr else ('Previously fetched official headlines; freshness is not guaranteed.' if stale else 'Official feed headlines (original language):')
    return {'mode':'cached_official_headlines' if stale else 'official_headlines','retrieval':'official_feed_timestamped','answer':intro+'\n'+'\n'.join(i.published.date().isoformat()+' — '+i.title[:300] for i in items),
            'citations':[{'id':i.id,'title':i.title,'url':i.url,'excerpt':i.title[:300],'kind':'official_headline','source_reference':'Published '+i.published.date().isoformat()} for i in items]}

def live_answer(query,language,db):
    return feed_lookup(query,language,db) or live.lookup(query,language)

@app.get('/api/intelligence/patterns')
def public_patterns(exam:Literal['All MPSC','Rajyaseva','Group B','Group C','Group B/C','Talathi','Police Bharti','ZP','Forest Guard']='All MPSC',u=Depends(current_user),db=Depends(db_session)):
    p=patterns(db,exam)['reviewed']
    return {'verified_evidence_records':p['count'],'years':p['years'],'subjects':p['subjects'],'topics':p['topics'],
            'notice':'Observed reviewed source-bound records only; not a prediction of future exam weight.'}

@app.get('/api/admin/intelligence')
def admin_intelligence(u=Depends(admin),db=Depends(db_session)):
    p=patterns(db)
    q=db.query(Question).filter(GENERATED_FILTER)
    return {'patterns':p,'generated_drafts':q.filter_by(reviewed=False).count(),'generated_approved':q.filter_by(reviewed=True).count(),
            'templates':list(TOPICS),'live_sources':live.status(),'automatic_draft_limit':100,'daily_automatic_batch':10,
            'automatic_enabled':automatic_enabled(),'external_ai_calls':0}

@app.post('/api/admin/intelligence/refresh/{source_key}')
def refresh_one(source_key:str,u=Depends(admin)):
    site=next((s for s in live.SITES if s.key==source_key),None)
    if not site:raise HTTPException(404,'Unknown official source')
    live.get(site)
    return next(s for s in live.status() if s['key']==source_key)

class GenerateInput(BaseModel):
    exam:Literal['All MPSC','Rajyaseva','Group B','Group C','Group B/C','Talathi','Police Bharti','ZP','Forest Guard']='All MPSC'
    count:int=Field(10,ge=1,le=50)
    topic:Literal['auto','percentage','average','ratio','discount','interest','speed','work','series','profit','fractions']='auto'
    difficulty:Literal['basic','mixed','advanced']='mixed'

def generate_batch(db,owner_id,v,system=False):
    # Lock the same owner row for all batches to prevent duplicate concurrent
    # inserts on the production PostgreSQL database.
    lock_owner=db.query(User).filter_by(is_admin=True).order_by(User.id).with_for_update().first()
    if not lock_owner:raise HTTPException(409,'Administrator not configured')
    if system:
        # Never create a new batch if one ran within the past day, including
        # after a service restart.
        if db.query(Audit).filter(Audit.action=='system_generate_practice',Audit.created_at>=datetime.utcnow()-timedelta(days=1)).first():
            return {'created':0,'reason':'daily_batch_already_run','ids':[]}
        pending=db.query(Question).filter(GENERATED_FILTER,Question.reviewed.is_(False)).count()
        if pending>=100:return {'created':0,'reason':'pending_limit','ids':[]}
    else:pending=0
    p=patterns(db,v.exam);weights=Counter(p['reviewed']['topics'])
    # Private source-bound drafts may guide template selection, but their
    # text, answer, and unreviewed statistical claims are never published.
    weights.update(p['pending']['topics'])
    count=min(v.count,max(0,100-pending)) if system else v.count
    known={fingerprint(en,mr) for en,mr in db.query(Question.en,Question.mr).yield_per(200)}
    rng=random.SystemRandom();ids=[]
    for _ in range(count*12):
        if len(ids)>=count:break
        topic=choose_topic(weights,rng) if v.topic=='auto' else v.topic
        row=build(topic,rng.randrange(1,2**62),v.exam,v.difficulty)
        if row['fingerprint'] in known:continue
        known.add(row['fingerprint'])
        options=row.pop('options')
        for k in ('fingerprint','topic','answer'):row.pop(k)
        q=Question(**row,options=json.dumps(options,ensure_ascii=False),reviewed=False)
        db.add(q);db.flush();ids.append(q.id)
    if ids:
        db.add(Audit(actor_id=owner_id,action='system_generate_practice' if system else 'generate_practice_drafts',
                     details=json.dumps({'count':len(ids),'exam':v.exam,'template_selection':'observed' if weights else 'balanced_templates','review_required':True})))
    db.commit()
    return {'created':len(ids),'ids':ids,'reviewed':False,'selection':'observed_evidence' if weights else 'balanced_templates','official_pyq':False}

@app.post('/api/admin/intelligence/generate')
def generate(v:GenerateInput,u=Depends(admin),db=Depends(db_session)):
    return generate_batch(db,u.id,v)

@app.post('/api/admin/intelligence/generate-geography')
def generate_geography(u=Depends(admin),db=Depends(db_session)):
    # Fetch the two fixed language editions, not arbitrary URLs. Fail closed
    # unless both are fresh and their independently extracted numbers agree.
    a,b=live.SITES[:2]
    er,mr=live.get(a),live.get(b)
    if any(not r.get('success') or live.now()-r['success']>live.TTL for r in (er,mr)):
        raise HTTPException(503,'Both official language editions must be available')
    rows=list(geography_drafts(er['body'],mr['body']))
    db.query(User).filter_by(is_admin=True).order_by(User.id).with_for_update().first()
    known={fingerprint(en,mr) for en,mr in db.query(Question.en,Question.mr)}
    ids=[]
    for row in rows:
        if row['fingerprint'] in known:continue
        options=row.pop('options')
        for k in ('fingerprint','topic','answer'):row.pop(k)
        q=Question(**row,options=json.dumps(options,ensure_ascii=False),reviewed=False)
        db.add(q);db.flush();ids.append(q.id)
    if ids:db.add(Audit(actor_id=u.id,action='generate_bilingual_geography_drafts',details=json.dumps({'count':len(ids),'source':'Maharashtra SDMA'})))
    db.commit()
    return {'created':len(ids),'matched_facts':len(rows),'ids':ids,'reviewed':False,'official_pyq':False}

@app.get('/api/admin/intelligence/drafts')
def list_drafts(offset:int=0,reviewed:bool=False,u=Depends(admin),db=Depends(db_session)):
    q=db.query(Question).filter(GENERATED_FILTER,Question.reviewed==reviewed)
    return {'total':q.count(),'questions':[dict(public_question(x),correct=x.correct,explanation_en=x.explanation_en,explanation_mr=x.explanation_mr) for x in q.order_by(Question.id.desc()).offset(max(0,offset)).limit(20)]}

class GeneratedReview(BaseModel):
    checked_bilingual:bool
    checked_solution:bool
    confirmed_not_official:bool

@app.post('/api/admin/intelligence/drafts/{qid}/approve')
def approve(qid:int,v:GeneratedReview,u=Depends(admin),db=Depends(db_session)):
    if not all((v.checked_bilingual,v.checked_solution,v.confirmed_not_official)):raise HTTPException(422,'Explicit bilingual, solution and origin review required')
    q=db.query(Question).filter_by(id=qid).with_for_update().first()
    if not q or not generated(q.source):raise HTTPException(404,'Generated question missing')
    if not q.reviewed:
        q.reviewed=True
        db.add(Audit(actor_id=u.id,action='approve_generated_practice',details=str(qid)));db.commit()
    return {'id':qid,'reviewed':True,'origin':'generated_practice'}

def automatic_enabled():
    return os.getenv('ENABLE_AUTO_PRACTICE', 'true' if os.getenv('RENDER')=='true' else 'false').lower()=='true'

def automatic_batch():
    with SessionLocal() as db:
        owner=db.query(User).filter_by(is_admin=True).order_by(User.id).first()
        if owner:generate_batch(db,owner.id,GenerateInput(count=10),system=True)

async def auto_loop():
    # Wait for normal startup and feed fetching. Sleeping free service resumes
    # work on wake; persistent audit prevents duplicate daily runs.
    await asyncio.sleep(20)
    while True:
        try:await asyncio.to_thread(automatic_batch)
        except Exception as exc:logging.warning('Automatic practice generation failed: %s',type(exc).__name__)
        await asyncio.sleep(3600)

@app.on_event('startup')
async def start_auto():
    if automatic_enabled():app.state.auto_practice_task=asyncio.create_task(auto_loop())

@app.on_event('shutdown')
async def stop_auto():
    task=getattr(app.state,'auto_practice_task',None)
    if task:task.cancel()

def select_mock(db,q, count,strategy,user_id,exam):
    if strategy=='random':return q.order_by(func.random()).limit(count).all()
    # Select within the eligible reviewed pool only. No draft or answer is
    # exposed. Use prior student errors or reviewed evidence distributions.
    rows=q.order_by(func.random()).limit(500).all()
    if not rows:return []
    if strategy=='pattern':
        weights=Counter(patterns(db,exam)['reviewed']['subjects'])
    else:
        history=db.query(Question.subject,func.count(Attempt.id),func.sum(cast(Attempt.correct,Integer))).join(Attempt,Attempt.question_id==Question.id).filter(Attempt.user_id==user_id).group_by(Question.subject).all()
        weights=Counter({sub:1+int(9*(n-(c or 0))/n) for sub,n,c in history if n})
    buckets={}
    for row in rows:buckets.setdefault(row.subject,[]).append(row)
    rng=random.SystemRandom();selected=[]
    while buckets and len(selected)<count:
        names=list(buckets);chosen=rng.choices(names,weights=[max(1,weights.get(s,0)) for s in names],k=1)[0]
        selected.append(buckets[chosen].pop())
        if not buckets[chosen]:del buckets[chosen]
    return selected
