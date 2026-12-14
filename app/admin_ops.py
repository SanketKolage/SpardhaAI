"""Admin-only inspection, rejection and reversible knowledge-source workflow."""
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from .main import app, db_session, admin, Question, Source, SourceInput, Audit, public_question
from .features import Candidate, ImportPage
import json

@app.get('/api/admin/questions/{qid}')
def get_question(qid:int,u=Depends(admin),db=Depends(db_session)):
    q=db.get(Question,qid)
    if not q:raise HTTPException(404,'Question missing')
    from .candidate_review import evidence_for
    candidate,evidence=evidence_for(db,qid)
    return dict(public_question(q),correct=q.correct,explanation_en=q.explanation_en,explanation_mr=q.explanation_mr,candidate_evidence=evidence,candidate_id=candidate.id if candidate else None)

@app.get('/api/admin/sources/{sid}')
def get_source(sid:int,u=Depends(admin),db=Depends(db_session)):
    s=db.get(Source,sid)
    if not s:raise HTTPException(404,'Source missing')
    return {'id':s.id,'title':s.title,'body':s.body,'url':s.url,'reviewed':s.reviewed}

@app.patch('/api/admin/sources/{sid}')
def edit_source(sid:int,v:SourceInput,u=Depends(admin),db=Depends(db_session)):
    s=db.get(Source,sid)
    if not s:raise HTTPException(404,'Source missing')
    for k,value in v.model_dump().items():setattr(s,k,value)
    s.reviewed=False
    db.add(Audit(actor_id=u.id,action='edit_source_unpublish',details=str(sid)));db.commit()
    return {'id':sid,'reviewed':False}

@app.patch('/api/admin/sources/{sid}/unpublish')
def unpublish_source(sid:int,u=Depends(admin),db=Depends(db_session)):
    s=db.get(Source,sid)
    if not s:raise HTTPException(404,'Source missing')
    s.reviewed=False
    db.add(Audit(actor_id=u.id,action='unpublish_source',details=str(sid)));db.commit()
    return {'id':sid,'reviewed':False}

@app.get('/api/admin/import/candidates/{cid}')
def get_candidate(cid:int,u=Depends(admin),db=Depends(db_session)):
    c=db.get(Candidate,cid)
    if not c:raise HTTPException(404,'Candidate missing')
    return dict(json.loads(c.payload),id=c.id,status=c.status)

class ReviewDecision(BaseModel):
    status:str=Field(pattern='^(pending|rejected)$')

@app.patch('/api/admin/import/candidates/{cid}/status')
def candidate_status(cid:int,v:ReviewDecision,u=Depends(admin),db=Depends(db_session)):
    c=db.query(Candidate).filter_by(id=cid).with_for_update().first()
    if not c:raise HTTPException(404,'Candidate missing')
    if c.status=='converted':raise HTTPException(409,'Converted candidates cannot be changed')
    c.status=v.status
    db.add(Audit(actor_id=u.id,action='candidate_'+v.status,details=str(cid)));db.commit()
    return {'id':cid,'status':c.status}

@app.get('/api/admin/content/status')
def content_status(u=Depends(admin),db=Depends(db_session)):
    return {'pages':db.query(ImportPage).count(),'pending':db.query(Candidate).filter_by(status='pending').count(),'converted':db.query(Candidate).filter_by(status='converted').count(),'rejected':db.query(Candidate).filter_by(status='rejected').count(),'questions':db.query(Question).count(),'sources':db.query(Source).count()}
