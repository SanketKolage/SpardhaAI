"""Private, resumable OCR evidence backfill and structured draft preparation.
No automatic publication or claim that uploaded evidence authenticates the publisher.
"""
import hashlib,json
from collections import Counter
from fastapi import Depends,HTTPException
from pydantic import BaseModel,Field,model_validator
from sqlalchemy.exc import IntegrityError
from .main import app,admin,db_session,Audit,Question,QuestionInput,User,public_question
from .features import Candidate
from .candidate_review import CandidateIdentity,identity
from .draft_evidence import DraftEvidence
from .question_generation import generated

def text_hash(row):
    return hashlib.sha256((row.get('raw_bilingual_question') or row.get('question') or '').encode('utf8')).hexdigest()

def evidence_dict(e):
    d=e.model_dump()
    for name in ('booklet','number','paper_url','key_url','key_sha256','key_page','key_option_one_based'):
        if d.get(name) is None:d.pop(name,None)
    return d

class AttachEvidence(BaseModel):
    reference_id:str|None=Field(default=None,pattern='^[0-9a-f]{64}$')
    candidate_id:int|None=Field(default=None,ge=1)
    candidate_fingerprint:str|None=Field(default=None,pattern='^[0-9a-f]{64}$')
    source:str=Field(min_length=1,max_length=500)
    page:int=Field(ge=1)
    number:int|None=None
    text_sha256:str=Field(pattern='^[0-9a-f]{64}$')
    evidence:DraftEvidence
    @model_validator(mode='after')
    def identify(self):
        if sum(bool(x) for x in (self.reference_id,self.candidate_id,self.candidate_fingerprint))!=1:
            raise ValueError('Exactly one existing candidate identity required')
        return self

class EvidenceBatch(BaseModel):
    records:list[AttachEvidence]=Field(min_length=1,max_length=50)
    skip_published:bool=False

def candidate_lookup(db,records):
    sources={r.source for r in records}
    rows=db.query(Candidate).filter(Candidate.source.in_(sources)).with_for_update().all()
    by_ref={};by_id={};by_fingerprint={}
    for c in rows:
        data=json.loads(c.payload);by_id[c.id]=(c,data);by_fingerprint[c.fingerprint]=(c,data)
        ref=data.get('reference_id')
        if ref:
            by_ref.setdefault(ref,[]).append((c,data))
    result=[]
    for r in records:
        if r.reference_id:
            matches=by_ref.get(r.reference_id,[])
            if len(matches)!=1:raise HTTPException(409,'Unknown or ambiguous existing candidate reference; no records changed')
            c,d=matches[0]
        elif getattr(r,'candidate_fingerprint',None):
            found=by_fingerprint.get(r.candidate_fingerprint)
            if not found:raise HTTPException(409,'Existing legacy candidate fingerprint/source not matched')
            c,d=found
        else:
            found=by_id.get(r.candidate_id)
            if not found:raise HTTPException(409,'Existing candidate ID/source not matched')
            c,d=found
        if c.source!=r.source or c.page!=r.page or d.get('number')!=r.number or text_hash(d)!=r.text_sha256:
            raise HTTPException(409,'Source, page, number or text digest differs; no records changed')
        result.append((c,d))
    if len({c.id for c,d in result})!=len(result):raise HTTPException(422,'Duplicate candidate in request')
    return result

@app.post('/api/admin/content-quality/attach-evidence')
def attach(v:EvidenceBatch,u=Depends(admin),db=Depends(db_session)):
    rows=candidate_lookup(db,v.records)
    count=unchanged=skipped=0;seen=set()
    for r,(c,d) in zip(v.records,rows):
        if c.status not in ('pending','converted'):raise HTTPException(409,'Only pending or converted drafts can receive evidence')
        if c.question_id and db.get(Question,c.question_id).reviewed:
            if v.skip_published:
                skipped+=1;continue
            raise HTTPException(409,'Withdraw a published question before changing its evidence')
        e=evidence_dict(r.evidence)
        if r.candidate_fingerprint:
            if e['key_status'] in ('publisher_pair_byte_match_ocr_pending','publisher_key_match_paper_unconfirmed'):
                raise HTTPException(422,'Legacy fingerprint alone cannot support publisher-document match claims')
            if e['record_key']!='legacy:'+r.candidate_fingerprint[:48]:
                raise HTTPException(422,'Legacy record key must bind its original candidate fingerprint')
        if e.get('number') is not None and e['number']!=r.number:raise HTTPException(422,'Evidence question number does not match original')
        if r.reference_id and e.get('booklet') and e.get('number'):
            expected=hashlib.sha256((e['paper_sha256']+':'+e['booklet']+':'+str(e['number'])).encode()).hexdigest()
            if expected!=r.reference_id:raise HTTPException(422,'Evidence source hash/booklet/number does not reproduce the reference')
        if e['key_status']=='publisher_pair_byte_match_ocr_pending' and d.get('suggested_answer_index') is not None and d['suggested_answer_index']+1!=e['key_option_one_based']:
            raise HTTPException(422,'Stored draft suggestion differs from attached answer-key row')
        ident=identity(e)
        if ident in seen:raise HTTPException(409,'Duplicate source identity in batch')
        seen.add(ident)
        prior=db.get(CandidateIdentity,ident)
        if prior and prior.candidate_id!=c.id:raise HTTPException(409,'Evidence identity is already bound to another candidate')
        old=d.get('evidence')
        if old:
            if evidence_dict(DraftEvidence.model_validate(old))!=e:raise HTTPException(409,'Existing evidence is immutable; review separately')
            unchanged+=1;continue
        if c.question_id:
            q=db.get(Question,c.question_id)
            if q.exam!=e['exam'] or (e['key_status']=='publisher_pair_byte_match_ocr_pending' and q.correct+1!=e['key_option_one_based']):
                raise HTTPException(409,'Converted draft exam or answer conflicts with the evidence')
        d['evidence']=e
        # Keep original fingerprint so re-importing the old OCR file is
        # idempotent. Bind the augmented fingerprint to the new identity.
        c.payload=json.dumps(d,ensure_ascii=False)
        enriched=hashlib.sha256(json.dumps(d,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        if not prior:db.add(CandidateIdentity(identity=ident,candidate_id=c.id,fingerprint=enriched))
        count+=1
    db.add(Audit(actor_id=u.id,action='attach_private_candidate_evidence',details=json.dumps({'attached':count,'unchanged':unchanged,'skipped_published':skipped,'published':0})))
    try:db.commit()
    except IntegrityError:db.rollback();raise HTTPException(409,'Concurrent evidence conflict')
    return {'attached':count,'unchanged':unchanged,'published':0,**({'skipped_published':skipped} if v.skip_published else {})}

@app.get('/api/admin/content-quality')
def summary(u=Depends(admin),db=Depends(db_session)):
    status=Counter();by_exam=Counter();evidence=Counter();prepared=Counter();flags=Counter()
    for c in db.query(Candidate).yield_per(150):
        status[c.status]+=1
        d=json.loads(c.payload);e=d.get('evidence')
        if e:
            evidence[e['key_status']]+=1;by_exam[e['exam']]+=1;flags.update(e.get('flags',[]))
            if c.status=='converted':prepared[e['key_status']]+=1
        else:evidence['missing_structured_evidence']+=1
    return {'candidate_status':dict(status),'evidence_status':dict(evidence),'by_exam':dict(by_exam),
            'converted_evidence':dict(prepared),'evidence_flags':dict(flags),'note':'Private document/answer-key evidence is not OCR or owner verification.'}

class PreparedDraftItem(BaseModel):
    reference_id:str=Field(pattern='^[0-9a-f]{64}$')
    source:str=Field(min_length=1,max_length=500)
    page:int=Field(ge=1)
    number:int=Field(ge=1)
    text_sha256:str=Field(pattern='^[0-9a-f]{64}$')
    question:QuestionInput
    # Explicit human comparison of complete paper text/options; not the
    # separate owner approval required to publish.
    checked_visual_source:bool
    checked_key_row:bool

class PreparedBatch(BaseModel):
    records:list[PreparedDraftItem]=Field(min_length=1,max_length=25)

@app.post('/api/admin/content-quality/prepare')
def prepare(v:PreparedBatch,u=Depends(admin),db=Depends(db_session)):
    # No question can be prepared through this path unless matched to the
    # existing OCR source identity and a publisher-pair answer-key row.
    rows=candidate_lookup(db,v.records)
    prepared=0;already=0;ids=[]
    for r,(c,d) in zip(v.records,rows):
        e=d.get('evidence') or {};qv=r.question
        if not (r.checked_visual_source and r.checked_key_row and e.get('key_status')=='publisher_pair_byte_match_ocr_pending'):
            raise HTTPException(422,'Explicit visual source and final-key row checks required')
        if generated(qv.source) or qv.exam!=e['exam'] or qv.correct+1!=e['key_option_one_based']:
            raise HTTPException(422,'Draft exam/answer does not match evidence')
        if c.status=='converted':
            q=db.get(Question,c.question_id)
            if not q or q.reviewed:raise HTTPException(409,'Existing question must remain a private draft')
            canonical={k:getattr(q,k) for k in ('subject','exam','en','mr','correct','explanation_en','explanation_mr','source')}
            canonical['options']=json.loads(q.options)
            if canonical!=qv.model_dump():raise HTTPException(409,'Converted draft differs; use the review workflow')
            already+=1;ids.append(q.id);continue
        if c.status!='pending':raise HTTPException(409,'Candidate is not pending')
        q=Question(**qv.model_dump(exclude={'options'}),options=json.dumps(qv.options,ensure_ascii=False),reviewed=False)
        db.add(q);db.flush();c.status='converted';c.question_id=q.id
        prepared+=1;ids.append(q.id)
    db.add(Audit(actor_id=u.id,action='prepare_source_checked_private_drafts',details=json.dumps({'prepared':prepared,'already':already,'published':0})))
    db.commit()
    return {'prepared':prepared,'already':already,'question_ids':ids,'published':0}
