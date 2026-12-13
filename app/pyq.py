"""Private staging -> source-matched publication. OCR suggestions never authorize publication."""
import hashlib,json,os,re
from pathlib import PurePosixPath
from datetime import datetime
from fastapi import Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import Column,Integer,String,DateTime,ForeignKey,UniqueConstraint
from .main import ensure_schema
from .main import app,Base,engine,db_session,SessionLocal,Question,QuestionInput,admin,Audit
from .features import ImportPage,Candidate

# The final designation and booklet A covers for these copies were visually inspected.
# Only these exact pairs are recognized; uploaded third-party keys are not inferred.
PAIRS={
 '2023':('MPSC Combined Group B and C Prelim 2023 (Question Paper).pdf','MPSC Combined Group B and C Prelim 2023 (Answer Key).pdf','Group B/C','2023-06-07'),
 '2024':('MPSC Group-C Prelim 2024 (Question Paper).pdf','MPSC Group-C Prelim 2024 (Final Answer Key).pdf','Group C','2025-07-03'),
}
PREFIX='Talathi Bharti /MPSC Group-C PYQs/'
class PYQPublication(Base):
    __tablename__='pyq_publications'
    id=Column(Integer,primary_key=True)
    question_id=Column(Integer,ForeignKey('questions.id'),nullable=False,unique=True)
    paper=Column(String(500),nullable=False)
    key_source=Column(String(500),nullable=False)
    paper_page=Column(Integer,nullable=False)
    key_page=Column(Integer,nullable=False)
    number=Column(Integer,nullable=False)
    booklet=Column(String(1),nullable=False)
    key_digest=Column(String(64),nullable=False)
    created_at=Column(DateTime,default=datetime.utcnow)
    __table_args__=(UniqueConstraint('paper','booklet','number'),)
ensure_schema()

def parse_key(raw,start):
    # Two parallel tables of 25 rows, each with number and A/B/C/D.
    tokens=raw.split()
    # Extract only the initial exact table; trailing document metadata is allowed.
    if len(tokens)<250:raise ValueError('Incomplete key')
    result={}
    for i in range(25):
        for offset,expected in [(0,start+i),(5,start+25+i)]:
            row=tokens[i*10+offset:i*10+offset+5]
            if row[0]!=str(expected) or any(x not in ('1','2','3','4','#') for x in row[1:]):
                raise ValueError('Ambiguous key table')
            result[expected]=tuple(None if x=='#' else int(x)-1 for x in row[1:])
    return result

class Review(BaseModel):
    year:str
    number:int=Field(ge=1,le=100)
    page:int=Field(ge=3,le=100)
    booklet:str=Field(pattern='^A$')
    visual_review:bool
    subject:str=Field(min_length=2,max_length=64)
    en:str=Field(min_length=5,max_length=4000)
    mr:str=Field(min_length=5,max_length=4000)
    options:list[str]=Field(min_length=4,max_length=4)
    correct:int=Field(ge=0,le=3)

class ReviewBatch(BaseModel):
    records:list[Review]=Field(min_length=1,max_length=100)

def link_candidates(db,source,page,number,qid):
    # Link identity only; the published transcription, not OCR, is the validated text.
    for c in db.query(Candidate).filter_by(source=source,page=page,status='pending'):
        if json.loads(c.payload).get('number')==number:
            c.status='converted';c.question_id=qid

def publish(batch,db):
    created=0;existing=0
    for r in batch.records:
        if not r.visual_review or r.year not in PAIRS:raise ValueError('Explicit visual review and supported pair required')
        from .review_bank import ReviewBankEntry
        if db.get(ReviewBankEntry,f'{r.year}:A:{r.number}'):raise ValueError('This question is staged in the source-bound review bank; approve it there')
        paper,key,exam,date=PAIRS[r.year]
        page=db.query(ImportPage).filter_by(source=PREFIX+paper,page=r.page,kind='paper').first()
        kp=1 if r.number<=50 else 2
        keyrow=db.query(ImportPage).filter_by(source=PREFIX+key,page=kp,kind='key',method='text').first()
        if not page or not keyrow:raise ValueError('Staged paper or reliable key absent')
        answers=parse_key(keyrow.text,1 if kp==1 else 51)
        answer=answers[r.number][0]
        if answer is None or answer!=r.correct:raise ValueError('Cancelled or mismatched key')
        old=db.query(PYQPublication).filter_by(paper=paper,booklet='A',number=r.number).first()
        if old:
            existing+=1
            link_candidates(db,PREFIX+paper,r.page,r.number,old.question_id)
            continue
        source=f'MPSC {r.year} • Set A Q{r.number}, paper p.{r.page}; final key {date} p.{kp} (supplied copies)'
        answer_label=r.options[answer]
        v=QuestionInput(subject=r.subject,exam=exam,en=r.en,mr=r.mr,options=r.options,correct=answer,source=source,
            explanation_en=f'Final answer key copy, Set A Q{r.number}: option {answer+1} — {answer_label}. No detailed reasoning supplied in key.',
            explanation_mr=f'अंतिम उत्तरतालिका प्रत, संच A प्रश्न {r.number}: पर्याय {answer+1} — {answer_label}. उत्तरतालिकेत सविस्तर स्पष्टीकरण नाही.')
        q=Question(**v.model_dump(exclude={'options'}),options=json.dumps(v.options,ensure_ascii=False),reviewed=True)
        db.add(q);db.flush()
        db.add(PYQPublication(question_id=q.id,paper=paper,key_source=key,paper_page=r.page,key_page=kp,number=r.number,booklet='A',key_digest=hashlib.sha256(keyrow.text.encode()).hexdigest()))
        link_candidates(db,PREFIX+paper,r.page,r.number,q.id)
        created+=1
    return {'published':created,'already_published':existing}

@app.post('/api/admin/pyq/publish')
def admin_publish(v:ReviewBatch,u=Depends(admin),db=Depends(db_session)):
    try:result=publish(v,db)
    except ValueError as e:db.rollback();raise HTTPException(422,str(e))
    db.add(Audit(actor_id=u.id,action='publish_source_matched_pyq',details=json.dumps(result)));db.commit();return result

@app.get('/api/admin/pyq/matches')
def matches(u=Depends(admin),db=Depends(db_session)):
    rows=[]
    for year,(paper,key,exam,date) in PAIRS.items():
        for page,start in [(1,1),(2,51)]:
            k=db.query(ImportPage).filter_by(source=PREFIX+key,page=page,method='text').first()
            if not k:continue
            try:answers=parse_key(k.text,start)
            except ValueError:continue
            all_publications={x.number for x in db.query(PYQPublication).filter_by(paper=paper)}
            published={x.number for x in db.query(PYQPublication).join(Question).filter(PYQPublication.paper==paper,Question.reviewed.is_(True))}
            candidates={}
            for c in db.query(Candidate).filter_by(source=PREFIX+paper,status='pending'):
                n=json.loads(c.payload).get('number')
                if n is not None:candidates.setdefault(n,[]).append({'id':c.id,'page':c.page})
            rows += [dict(year=year,paper=paper,key=key,key_page=page,number=n,booklet='A',correct=a[0],draft_candidates=candidates.get(n,[]),status='published' if n in published else 'withheld' if n in all_publications else 'cancelled' if a[0] is None else 'requires_visual_review') for n,a in answers.items()]
    return {'rows':rows,'note':'Key mapping does not verify OCR questions. Review the actual booklet and all four options before publishing.'}

@app.get('/api/content/status')
def status(db=Depends(db_session)):
    return {'reviewed_questions':db.query(Question).filter_by(reviewed=True).count(),
            'source_matched_questions':db.query(PYQPublication).join(Question).filter(Question.reviewed.is_(True)).count(),
            'provenance':'Source-matched questions use visually reviewed supplied paper and final-key copies; publisher authenticity has not been independently certified.'}

@app.on_event('startup')
def private_release_batch():
    raw=os.getenv('VERIFIED_PYQ_BATCH','')
    if not raw:return
    try:
        if len(raw.encode())>100000:raise ValueError('Batch too large')
        v=ReviewBatch.model_validate_json(raw)
        with SessionLocal() as db:
            result=publish(v,db);db.commit()
        print('Source-matched PYQ release:',result)
    except Exception as e:
        # No payload, filenames or secrets in logs.
        print('Source-matched PYQ batch rejected:',type(e).__name__)
