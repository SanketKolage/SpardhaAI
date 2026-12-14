"""Require independent final-key, text and rights approval for private OCR drafts."""
import hashlib,json
from datetime import datetime
from urllib.parse import urlsplit
from fastapi import Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import Column,String,Integer,DateTime,ForeignKey
from .main import ensure_schema
from .main import app,Base,engine,Question,Audit,admin,db_session
from .features import Candidate

class CandidateIdentity(Base):
    __tablename__='candidate_identities'
    identity=Column(String(64),primary_key=True)
    candidate_id=Column(Integer,ForeignKey('content_candidates.id'),unique=True,nullable=False)
    fingerprint=Column(String(64),nullable=False)
class CandidateApproval(Base):
    __tablename__='candidate_approvals'
    question_id=Column(Integer,ForeignKey('questions.id'),primary_key=True)
    candidate_id=Column(Integer,ForeignKey('content_candidates.id'),unique=True,nullable=False)
    year=Column(String(4),index=True,nullable=False)
    official_key_url=Column(String(600),nullable=False)
    reference=Column(String(200),nullable=False)
    approved_by=Column(Integer,ForeignKey('users.id'),nullable=False)
    approved_at=Column(DateTime,nullable=False,default=datetime.utcnow)
ensure_schema()

def identity(evidence):
    return hashlib.sha256((evidence['paper_sha256']+'\0'+evidence['record_key']).encode()).hexdigest()
def evidence_for(db,qid):
    c=db.query(Candidate).filter_by(question_id=qid).first()
    return (c,json.loads(c.payload).get('evidence')) if c else (None,None)

def official_url(url):
    try:
        u=urlsplit(url);h=u.hostname or ''
        return u.scheme=='https' and not u.username and not u.password and u.port in (None,443) and bool(u.path.strip('/')) and (h in ('mpsc.gov.in','mahabhumi.gov.in','maharashtra.gov.in') or h.endswith(('.mpsc.gov.in','.mahabhumi.gov.in','.maharashtra.gov.in')))
    except ValueError:return False

class ApproveCandidate(BaseModel):
    checked_paper:bool
    checked_bilingual_text:bool
    checked_final_key:bool
    checked_rights:bool
    official_key_url:str=Field(max_length=600)
    key_reference:str=Field(min_length=5,max_length=200)
    correct:int=Field(ge=0,le=3)

@app.post('/api/admin/questions/{qid}/approve-candidate')
def approve(qid:int,v:ApproveCandidate,u=Depends(admin),db=Depends(db_session)):
    q=db.query(Question).filter_by(id=qid).with_for_update().first()
    if not q:raise HTTPException(404,'Question not found')
    c,e=evidence_for(db,qid)
    if not c or not e:raise HTTPException(422,'No structured source evidence')
    if e['key_status']=='official_full_marks_no_score':raise HTTPException(422,'Full-marks/disputed question cannot be published as a scored MCQ')
    if not all((v.checked_paper,v.checked_bilingual_text,v.checked_final_key,v.checked_rights)):
        raise HTTPException(422,'Explicit original paper, bilingual text, final key and rights review required')
    if not official_url(v.official_key_url) or v.correct!=q.correct:raise HTTPException(422,'Independently checked official key URL, precise reference and matching answer required')
    if q.exam!=e['exam']:raise HTTPException(422,'The exam must match the source evidence')
    if e['key_status']=='publisher_pair_byte_match_ocr_pending' and (v.official_key_url!=e.get('key_url') or v.correct+1!=e.get('key_option_one_based')):
        raise HTTPException(422,'Approval must match the recorded official final-key URL and option')
    # Approval is an owner attestation. A URL format is not official key authentication.
    row=db.get(CandidateApproval,qid) or CandidateApproval(question_id=qid,candidate_id=c.id,year=e['year'])
    row.official_key_url=v.official_key_url;row.reference=v.key_reference;row.approved_by=u.id;row.approved_at=datetime.utcnow()
    q.reviewed=True;db.add(row);db.add(Audit(actor_id=u.id,action='approve_ocr_candidate',details=json.dumps({'question_id':qid,'year':e['year'],'owner_attested':True,'key_reference':v.key_reference})));db.commit()
    return {'id':qid,'reviewed':True}
