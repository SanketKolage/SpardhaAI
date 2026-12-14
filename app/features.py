"""Persistent mock sessions, private content staging and auditable administration."""
import json, hashlib, random
from datetime import datetime, timedelta
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, UniqueConstraint, or_
from pydantic import BaseModel, Field
from fastapi import Depends, HTTPException
from .main import ensure_schema
from .main import (app, Base, engine, db_session, current_user, admin, User, Question,
                   Attempt, Audit, public_question, QuestionInput, Source, Subscription)

class MockSession(Base):
    __tablename__='mock_sessions'
    id=Column(Integer,primary_key=True)
    user_id=Column(Integer,ForeignKey('users.id'),index=True,nullable=False)
    snapshot=Column(Text,nullable=False)
    exam=Column(String(64),nullable=False)
    started=Column(DateTime,default=datetime.utcnow)
    deadline=Column(DateTime,nullable=False)
    submitted=Column(DateTime)
    result=Column(Text)

class ImportPage(Base):
    __tablename__='import_pages'
    id=Column(Integer,primary_key=True)
    fingerprint=Column(String(64),unique=True,nullable=False)
    source=Column(String(500),nullable=False)
    exam=Column(String(64),nullable=False)
    year=Column(String(12))
    page=Column(Integer,nullable=False)
    kind=Column(String(16),nullable=False)
    method=Column(String(20),nullable=False)
    text=Column(Text,nullable=False)
    status=Column(String(20),default='pending',nullable=False)

ensure_schema()

class StartMock(BaseModel):
    exam:str=Field(default='All MPSC',max_length=64)
    subject:str=Field(default='',max_length=64)
    count:int=Field(default=20,ge=1,le=100)
    demo:bool=False
    year:str=Field(default='',max_length=4)
    origin:str=Field(default='reviewed',pattern='^(reviewed|generated)$')
    strategy:str=Field(default='random',pattern='^(random|pattern|adaptive)$')

def eligible(db,exam='All MPSC',subject='',demo=False,year='',origin='reviewed'):
    q=db.query(Question).filter(Question.source=='Original illustrative sample; not official' if demo else Question.reviewed.is_(True))
    from .question_generation import PREFIX
    if origin not in ('reviewed','generated') or (origin=='generated' and (demo or year)):raise HTTPException(422,'Generated practice cannot be combined with demo or official PYQ year')
    if not demo:q=q.filter(Question.source.startswith(PREFIX) if origin=='generated' else ~Question.source.startswith(PREFIX))
    if exam!='All MPSC' and not demo:q=q.filter(Question.exam.in_([exam,'All MPSC']+(['Group B/C'] if exam in ('Group B','Group C') else [])))
    if subject:
        aliases={'Mathematics':['Mathematics','Aptitude','Quantitative Aptitude'],'Economy':['Economy','Economics'],'Reasoning':['Reasoning','Logical Reasoning'],'Polity':['Polity','Indian Polity']}
        q=q.filter(Question.subject.in_(aliases.get(subject,[subject])))
    if year:
        from .pyq import PAIRS,PYQPublication
        from .review_bank import ReviewBankEntry
        from .candidate_review import CandidateApproval
        if len(year)!=4 or not year.isascii() or not year.isdigit() or not 2011<=int(year)<=datetime.utcnow().year or demo:raise HTTPException(422,'Invalid PYQ year filter')
        filters=[Question.id.in_(db.query(ReviewBankEntry.question_id).filter_by(year=year)), Question.id.in_(db.query(CandidateApproval.question_id).filter_by(year=year))]
        if year in PAIRS:filters.append(Question.id.in_(db.query(PYQPublication.question_id).filter_by(paper=PAIRS[year][0])))
        q=q.filter(or_(*filters))
    return q

@app.post('/api/mocks')
def start_mock(v:StartMock,u=Depends(current_user),db=Depends(db_session)):
    from .entitlements import limits_for,day_start_utc
    db.query(User).filter_by(id=u.id).with_for_update().one()
    limits=limits_for(db,u.id)
    if v.count>limits['mock_questions']:raise HTTPException(403,f'Your plan allows up to {limits["mock_questions"]} questions per mock')
    if db.query(MockSession).filter(MockSession.user_id==u.id,MockSession.started>=day_start_utc()).count()>=limits['mocks_per_day']:
        raise HTTPException(429,'Daily mock quota reached (resets at midnight IST)')
    from sqlalchemy import func
    from .intelligence import select_mock
    rows=select_mock(db,eligible(db,v.exam,v.subject,v.demo,v.year,v.origin),v.count,'random' if v.demo else v.strategy,u.id,v.exam)
    if not rows:raise HTTPException(404,'No reviewed questions for this filter. Try another subject or exam.')
    snap=[dict(public_question(q),correct=q.correct,explanation_en=q.explanation_en,explanation_mr=q.explanation_mr) for q in rows]
    now=datetime.utcnow();m=MockSession(user_id=u.id,exam=v.exam,snapshot=json.dumps(snap,ensure_ascii=False),started=now,deadline=now+timedelta(seconds=90*len(rows)))
    db.add(m);db.commit()
    return mock_public(m)

def mock_public(m):
    return {'id':m.id,'exam':m.exam,'deadline':m.deadline.isoformat()+'Z','submitted':bool(m.submitted),'questions':[{k:v for k,v in q.items() if k not in ('correct','explanation_en','explanation_mr')} for q in json.loads(m.snapshot)],'result':json.loads(m.result) if m.result else None}

@app.get('/api/mocks')
def mock_history(u=Depends(current_user),db=Depends(db_session)):
    return [dict(id=m.id,exam=m.exam,deadline=m.deadline.isoformat()+'Z',submitted=bool(m.submitted),result=json.loads(m.result) if m.result else None) for m in db.query(MockSession).filter_by(user_id=u.id).order_by(MockSession.id.desc()).limit(50)]

@app.get('/api/mocks/{mid}')
def get_mock(mid:int,u=Depends(current_user),db=Depends(db_session)):
    m=db.query(MockSession).filter_by(id=mid,user_id=u.id).first()
    if not m:raise HTTPException(404,'Mock not found')
    return dict(mock_public(m),answers={a.question_id:a.selected for a in db.query(MockAnswer).filter_by(mock_id=mid)})

class SubmitMock(BaseModel):
    answers:dict[int,int]=Field(default_factory=dict,max_length=100)

@app.post('/api/mocks/{mid}/submit')
def submit_mock(mid:int,v:SubmitMock,u=Depends(current_user),db=Depends(db_session)):
    m=db.query(MockSession).filter_by(id=mid,user_id=u.id).with_for_update().first()
    if not m:raise HTTPException(404,'Mock not found')
    if m.result:return json.loads(m.result)
    snap=json.loads(m.snapshot);ids={q['id'] for q in snap}
    if any(i not in ids or a not in range(4) for i,a in v.answers.items()):raise HTTPException(422,'Invalid answer')
    late=datetime.utcnow()>m.deadline
    answers={a.question_id:a.selected for a in db.query(MockAnswer).filter_by(mock_id=mid)}
    if not late:answers.update(v.answers)
    feedback={}
    for q in snap:
        sel=answers.get(q['id'])
        if sel is None:continue
        correct=sel==q['correct']
        feedback[q['id']]={'correct':correct,'correct_index':q['correct'],'explanation_en':q['explanation_en'],'explanation_mr':q['explanation_mr']}
        db.add(Attempt(user_id=u.id,question_id=q['id'],selected=sel,correct=correct))
    correct=sum(f['correct'] for f in feedback.values())
    result={'total':len(snap),'answered':len(feedback),'correct':correct,'score':correct,'expired':late,'feedback':feedback}
    m.result=json.dumps(result,ensure_ascii=False);m.submitted=datetime.utcnow();db.commit();return result

class PageInput(BaseModel):
    source:str=Field(min_length=1,max_length=500)
    exam:str=Field(min_length=1,max_length=64)
    year:str|None=Field(default=None,max_length=12)
    page:int=Field(ge=1)
    kind:str=Field(pattern='^(paper|key)$')
    method:str=Field(pattern='^(text|ocr_review|needs_ocr)$')
    text:str=Field(max_length=30000)

class PageBatch(BaseModel):
    pages:list[PageInput]=Field(min_length=1,max_length=50)

@app.post('/api/admin/import/pages')
def import_pages(v:PageBatch,u=Depends(admin),db=Depends(db_session)):
    inserted=0
    for p in v.pages:
        fingerprint=hashlib.sha256(f'{p.source}:{p.page}'.encode()).hexdigest()
        old=db.query(ImportPage).filter_by(fingerprint=fingerprint).first()
        if old:
            if old.status=='pending' and old.method=='needs_ocr' and p.method!='needs_ocr':
                old.text=p.text;old.method=p.method
            continue
        db.add(ImportPage(**p.model_dump(),fingerprint=fingerprint));inserted+=1
    db.add(Audit(actor_id=u.id,action='import_pages',details=str(inserted)));db.commit()
    return {'inserted':inserted,'received':len(v.pages)}

@app.get('/api/admin/import/pages')
def list_pages(offset:int=0,limit:int=25,search:str='',u=Depends(admin),db=Depends(db_session)):
    q=db.query(ImportPage)
    if search:q=q.filter(or_(ImportPage.source.ilike('%'+search[:120]+'%'),ImportPage.exam.ilike('%'+search[:120]+'%')))
    return {'total':q.count(),'pages':[{'id':p.id,'source':p.source,'exam':p.exam,'year':p.year,'page':p.page,'kind':p.kind,'method':p.method,'text':p.text,'status':p.status} for p in q.order_by(ImportPage.exam,ImportPage.id).offset(max(0,offset)).limit(min(50,max(1,limit)))]}

@app.patch('/api/admin/questions/{qid}')
def edit_question(qid:int,v:QuestionInput,u=Depends(admin),db=Depends(db_session)):
    q=db.get(Question,qid)
    if not q:raise HTTPException(404,'Question missing')
    from .question_generation import generated
    if generated(q.source) or generated(v.source):raise HTTPException(422,'Generated practice provenance is immutable; unpublish and regenerate instead')
    from .pyq import PYQPublication
    from .review_bank import ReviewBankEntry
    if db.query(ReviewBankEntry).filter_by(question_id=qid).first():raise HTTPException(422,'Source-bound review packet is immutable; unpublish it for correction')
    if db.query(PYQPublication).filter_by(question_id=qid).first():raise HTTPException(422,'Source-matched PYQ is immutable; unpublish it if correction is required')
    for k,x in v.model_dump(exclude={'options'}).items():setattr(q,k,x)
    q.options=json.dumps(v.options,ensure_ascii=False);q.reviewed=False
    db.add(Audit(actor_id=u.id,action='edit_question_unpublish',details=str(qid)));db.commit()
    return {'id':qid,'reviewed':False}

@app.patch('/api/admin/questions/{qid}/unpublish')
def unpublish(qid:int,u=Depends(admin),db=Depends(db_session)):
    q=db.get(Question,qid)
    if not q:raise HTTPException(404,'Question missing')
    q.reviewed=False
    # Even demos explicitly unpublished must not appear in demos.
    if q.source=='Original illustrative sample; not official':q.source='Archived illustrative sample'
    db.add(Audit(actor_id=u.id,action='unpublish_question',details=str(qid)));db.commit()
    return {'id':qid,'reviewed':False}

@app.get('/api/admin/subscriptions')
def admin_subscriptions(u=Depends(admin),db=Depends(db_session)):
    return [{'user_id':s.user_id,'plan':s.plan,'status':s.status,'expires_at':s.expires_at.isoformat() if s.expires_at else None} for s in db.query(Subscription).order_by(Subscription.id.desc()).limit(100)]

@app.get('/api/admin/audit')
def audit(u=Depends(admin),db=Depends(db_session)):
    return [{'actor_id':x.actor_id,'action':x.action,'details':x.details,'created_at':x.created_at.isoformat()} for x in db.query(Audit).order_by(Audit.id.desc()).limit(100)]

# A one-time enrollment flow for free hosts with no interactive server shell.
import os,hmac
from sqlalchemy.exc import IntegrityError

class OwnerEnrollment(Base):
    __tablename__='owner_enrollment'
    id=Column(Integer,primary_key=True)
    user_id=Column(Integer,ForeignKey('users.id'),nullable=False)
    created_at=Column(DateTime,default=datetime.utcnow)

class OwnerClaim(BaseModel):
    code:str=Field(min_length=32,max_length=256)

@app.post('/api/auth/claim-owner')
def claim_owner(v:OwnerClaim,u=Depends(current_user),db=Depends(db_session)):
    expected=os.getenv('OWNER_SETUP_TOKEN','')
    email=os.getenv('OWNER_EMAIL','').strip().lower()
    if not expected or len(expected)<32 or not email:raise HTTPException(404,'Owner enrollment disabled')
    if u.email!=email or not hmac.compare_digest(expected,v.code):raise HTTPException(403,'Owner enrollment denied')
    if db.get(OwnerEnrollment,1) or db.query(User).filter_by(is_admin=True).first():raise HTTPException(409,'Owner already enrolled')
    db.add(OwnerEnrollment(id=1,user_id=u.id));u.is_admin=True
    db.add(Audit(actor_id=u.id,action='owner_enrollment',details=''))
    try:db.commit()
    except IntegrityError:
        db.rollback();raise HTTPException(409,'Owner already enrolled')
    return {'is_admin':True}

class MockAnswer(Base):
    __tablename__='mock_answers'
    id=Column(Integer,primary_key=True)
    mock_id=Column(Integer,ForeignKey('mock_sessions.id'),index=True,nullable=False)
    question_id=Column(Integer,nullable=False)
    selected=Column(Integer,nullable=False)
    __table_args__=(UniqueConstraint('mock_id','question_id'),)

class SaveMockAnswer(BaseModel):
    question_id:int
    selected:int=Field(ge=0,le=3)

@app.post('/api/mocks/{mid}/answer')
def save_mock_answer(mid:int,v:SaveMockAnswer,u=Depends(current_user),db=Depends(db_session)):
    m=db.query(MockSession).filter_by(id=mid,user_id=u.id).with_for_update().first()
    if not m:raise HTTPException(404,'Mock not found')
    if m.submitted or datetime.utcnow()>m.deadline:raise HTTPException(409,'Mock is closed')
    if v.question_id not in {q['id'] for q in json.loads(m.snapshot)}:raise HTTPException(422,'Invalid question')
    a=db.query(MockAnswer).filter_by(mock_id=mid,question_id=v.question_id).first()
    if a:a.selected=v.selected
    else:db.add(MockAnswer(mock_id=mid,question_id=v.question_id,selected=v.selected))
    db.commit();return {'saved':True}

ensure_schema()

class Candidate(Base):
    __tablename__='content_candidates'
    id=Column(Integer,primary_key=True)
    fingerprint=Column(String(64),unique=True,nullable=False)
    source=Column(String(500),nullable=False)
    page=Column(Integer,nullable=False)
    payload=Column(Text,nullable=False)
    status=Column(String(20),nullable=False,default='pending')
    question_id=Column(Integer,ForeignKey('questions.id'),nullable=True)

from .draft_evidence import DraftEvidence
class CandidateInput(BaseModel):
    source:str=Field(max_length=500)
    page:int=Field(ge=1)
    number:int|None=None
    reference_id:str|None=Field(default=None,max_length=64)
    question:str|None=Field(default=None,max_length=8000)
    raw_bilingual_question:str|None=Field(default=None,max_length=16000)
    options:list[str]|None=Field(default=None,max_length=4)
    suggested_answer_index:int|None=Field(default=None,ge=0,le=3)
    note:str|None=Field(default=None,max_length=500)
    evidence:DraftEvidence|None=None

class CandidateBatch(BaseModel):
    candidates:list[CandidateInput]=Field(min_length=1,max_length=50)

@app.post('/api/admin/import/candidates')
def import_candidates(v:CandidateBatch,u=Depends(admin),db=Depends(db_session)):
    from .candidate_review import CandidateIdentity,identity
    inserted=0
    for candidate in v.candidates:
        raw=candidate.model_dump()
        if raw.get('evidence') is None:raw.pop('evidence',None)
        else:
            # Preserve the original Talathi evidence fingerprint by omitting
            # newly introduced optional fields when absent.
            for name in ('booklet','number','paper_url','key_url','key_sha256','key_page','key_option_one_based'):
                if raw['evidence'].get(name) is None:raw['evidence'].pop(name,None)
        if not (candidate.question or candidate.raw_bilingual_question):raise HTTPException(422,'Missing draft text')
        key=hashlib.sha256(json.dumps(raw,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        evidence=raw.get('evidence')
        if evidence:
            ident=identity(evidence);prior=db.get(CandidateIdentity,ident)
            if prior:
                if prior.fingerprint!=key:raise HTTPException(409,'Source identity already staged with different text; owner review required')
                continue
        if db.query(Candidate).filter_by(fingerprint=key).first():continue
        row=Candidate(fingerprint=key,source=candidate.source,page=candidate.page,payload=json.dumps(raw,ensure_ascii=False));db.add(row);db.flush()
        if evidence:db.add(CandidateIdentity(identity=ident,candidate_id=row.id,fingerprint=key))
        inserted+=1
    db.add(Audit(actor_id=u.id,action='import_candidates',details=str(inserted)));db.commit();return {'inserted':inserted}

@app.get('/api/admin/import/candidates')
def list_candidates(offset:int=0,limit:int=25,search:str='',status:str='pending',u=Depends(admin),db=Depends(db_session)):
    if status not in ('pending','rejected','converted'):raise HTTPException(422,'Invalid candidate status')
    q=db.query(Candidate).filter_by(status=status)
    if search:q=q.filter(Candidate.source.ilike('%'+search[:120]+'%'))
    return {'total':q.count(),'candidates':[dict(json.loads(x.payload),id=x.id,status=x.status) for x in q.order_by(Candidate.id).offset(max(0,offset)).limit(min(50,max(1,limit)))]}

@app.post('/api/admin/import/candidates/{cid}/convert')
def convert_candidate(cid:int,v:QuestionInput,u=Depends(admin),db=Depends(db_session)):
    from .question_generation import generated
    if generated(v.source):raise HTTPException(422,'Use generated-practice workflow')
    c=db.query(Candidate).filter_by(id=cid,status='pending').with_for_update().first()
    if not c:raise HTTPException(404,'Pending candidate not found')
    evidence=json.loads(c.payload).get('evidence')
    if evidence and (evidence['key_status']=='official_full_marks_no_score' or v.exam!=evidence['exam']):raise HTTPException(422,'Disputed full-marks item or incorrect exam category')
    if evidence and evidence['key_status']=='publisher_pair_byte_match_ocr_pending' and v.correct+1!=evidence['key_option_one_based']:raise HTTPException(422,'Answer does not match recorded final-key option')
    q=Question(**v.model_dump(exclude={'options'}),options=json.dumps(v.options,ensure_ascii=False),reviewed=False)
    db.add(q);db.flush();c.status='converted';c.question_id=q.id
    db.add(Audit(actor_id=u.id,action='convert_candidate',details=f'{cid}:{q.id}'));db.commit()
    return {'id':q.id,'reviewed':False}

ensure_schema()
