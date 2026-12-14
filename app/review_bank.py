"""Immutable private source-bound PYQ staging and explicit owner approval.

No auto-import at startup, no auto-publication, no AI or payment calls.
The hash catalog binds previously compared source records; owner still checks
the original paper, answer key, rights and transcription before review.
"""
import json,re
from datetime import datetime
from urllib.parse import urlsplit
from collections import Counter
from fastapi import Depends,HTTPException
from pydantic import BaseModel,Field,StrictBool,ConfigDict
from sqlalchemy import Column,DateTime,ForeignKey,Integer,String,Text
from sqlalchemy.exc import IntegrityError
from .main import ensure_schema
from .main import app,Base,engine,db_session,admin,Question,QuestionMedia,Audit,public_question,QuestionInput,User
from .pyq_packet import CATALOG_VERSION,DIRECT,MIRROR,YEARS,item_key,validate_packet,sha,hash_bytes

# Source-file re-audit found the Set A option agrees, but another recorded
# booklet entry is inconsistent with the hash-matched final key. Hold the
# immutable record until a corrected catalog/digest is independently reviewed.
EVIDENCE_HOLDS={
    '2019:A:77':'Supplied final key row: Set D is 2, staged row records 1.',
    '2021:A:41':'Supplied final key row: Set D is 1, staged row records 2.',
    '2025:A:40':'Supplied final key row: Set D is 3, staged row records 4.',
}

class ReviewCatalog(Base):
    __tablename__='review_catalogs'
    version=Column(String(80),primary_key=True)
    payload=Column(Text,nullable=False)
    digest=Column(String(64),nullable=False)
    installed_by=Column(Integer,ForeignKey('users.id'),nullable=False)
    installed_at=Column(DateTime,default=datetime.utcnow,nullable=False)

def load_catalog(db):
    row=db.get(ReviewCatalog,CATALOG_VERSION)
    return json.loads(row.payload) if row else {'version':CATALOG_VERSION,'items':{}}

class CatalogImport(BaseModel):
    version:str
    items:dict[str,list[str]]=Field(min_length=1,max_length=700)

@app.post('/api/admin/review-bank/catalog')
def install_catalog(v:CatalogImport,u=Depends(admin),db=Depends(db_session)):
    if v.version!=CATALOG_VERSION:raise HTTPException(422,'Unsupported catalog version')
    for key,x in v.items.items():
        parts=key.split(':')
        if len(parts)!=3 or parts[0] not in YEARS or parts[1]!='A' or re.fullmatch(r'(?:[1-9]|[1-9][0-9]|100)',parts[2]) is None or len(x)!=3 or not sha(x[0]) or x[1] not in (DIRECT,MIRROR) or x[2] not in ('text','image'):
            raise HTTPException(422,'Invalid catalog item')
    raw=json.dumps(v.model_dump(),ensure_ascii=False,sort_keys=True,separators=(',',':'))
    digest=hash_bytes(raw.encode('utf8'));old=db.get(ReviewCatalog,v.version)
    if old:
        if old.digest!=digest:raise HTTPException(409,'Catalog is immutable; a different catalog is already installed')
        return {'catalog_installed':True,'records':len(v.items),'already_installed':True}
    db.add(ReviewCatalog(version=v.version,payload=raw,digest=digest,installed_by=u.id))
    db.add(Audit(actor_id=u.id,action='install_private_review_catalog',details=json.dumps({'records':len(v.items),'version':v.version})))
    try:db.commit()
    except IntegrityError:
        db.rollback();raise HTTPException(409,'Concurrent catalog install; retry')
    return {'catalog_installed':True,'records':len(v.items),'already_installed':False}

class ReviewBankEntry(Base):
    __tablename__='review_bank_entries'
    item_key=Column(String(32),primary_key=True)
    question_id=Column(Integer,ForeignKey('questions.id'),unique=True,nullable=False)
    year=Column(String(4),index=True,nullable=False)
    number=Column(Integer,nullable=False)
    digest=Column(String(64),nullable=False)
    evidence_status=Column(String(100),nullable=False)
    evidence_json=Column(Text,nullable=False)
    staged_by=Column(Integer,ForeignKey('users.id'),nullable=False)
    staged_at=Column(DateTime,default=datetime.utcnow,nullable=False)
    approved_by=Column(Integer,ForeignKey('users.id'))
    approved_at=Column(DateTime)
    owner_key_reference=Column(String(600))
ensure_schema()

class StageBank(BaseModel):
    catalog_version:str
    records:list[dict]=Field(min_length=1,max_length=25)
class OwnerApproval(BaseModel):
    digest:str=Field(pattern='^[0-9a-f]{64}$')
    checked_paper:bool
    checked_options_and_text:bool
    checked_final_key:bool
    checked_content_rights:bool
    checked_diagram:bool=False
    official_key_reference:str=Field(default='',max_length=600)

def validate_catalog_record(packet,catalog):
    validate_packet(packet)
    k=item_key(packet);expected=catalog['items'].get(k)
    if expected!=[packet['digest'],packet['evidence_status'],'image' if packet['diagram'] else 'text']:
        raise ValueError('Record is absent from the pinned private review catalog or was changed')
    return k

def source_label(p):
    return f"MPSC {p['year']} Set A Q{p['number']} · paper p.{p['page']}, final key p.{p['key_page']} · "+('publisher viewer matched; owner review' if p['evidence_status']==DIRECT else 'supplied/mirror key; owner official-key review')

def question_from_packet(p):
    option=p['options'][p['correct']]
    # Answer keys are not detailed explanations. Do not manufacture reasoning.
    v=QuestionInput(subject=p['subject'],exam=p['exam'],en=p['en'],mr=p['mr'],options=p['options'],correct=p['correct'],
      source=source_label(p),explanation_en=f"Final key, Set A Q{p['number']}: option {p['correct']+1} — {option}. The answer key does not supply detailed reasoning.",
      explanation_mr=f"अंतिम उत्तरतालिका, संच A प्रश्न {p['number']}: पर्याय {p['correct']+1} — {option}. उत्तरतालिकेत सविस्तर स्पष्टीकरण दिलेले नाही.")
    return Question(**v.model_dump(exclude={'options'}),options=json.dumps(v.options,ensure_ascii=False),reviewed=False)

def official_reference(url):
    try:
        v=urlsplit(url)
        return v.scheme=='https' and v.hostname in ('mpsc.gov.in','www.mpsc.gov.in') and not v.username and not v.password and v.port in (None,443) and bool(v.path and v.path!='/')
    except ValueError:return False

def evidence(packet):
    # Store bilingual options/provenance, not a second copy of the image bytes.
    info={k:v for k,v in packet.items() if k not in ('en','mr','options','correct','diagram')}
    if packet['diagram']:info['diagram']={k:v for k,v in packet['diagram'].items() if k!='png_b64'}
    else:info['diagram']=None
    return info

def state(entry,q):
    return 'published' if q.reviewed else 'withdrawn' if entry.approved_at else 'pending'

def view(entry,q,full=False):
    r={'item_key':entry.item_key,'digest':entry.digest,'year':entry.year,'number':entry.number,
       'evidence_status':entry.evidence_status,'question_id':q.id,'subject':q.subject,'exam':q.exam,
       'status':state(entry,q),'has_diagram':q.media is not None,'evidence_hold':EVIDENCE_HOLDS.get(entry.item_key),
       'approved_at':entry.approved_at.isoformat() if entry.approved_at else None}
    if full:
        r.update(question=public_question(q),correct=q.correct,evidence=json.loads(entry.evidence_json),
                 owner_key_reference=entry.owner_key_reference)
    return r

@app.post('/api/admin/review-bank/stage')
def stage_bank(v:StageBank,u=Depends(admin),db=Depends(db_session)):
    if v.catalog_version!=CATALOG_VERSION:raise HTTPException(422,'Wrong review catalog version')
    try:
        catalog=load_catalog(db)
        if not catalog['items']:raise ValueError('Install the private owner review catalog first')
        keys=[validate_catalog_record(p,catalog) for p in v.records]
        if len(set(keys))!=len(keys):raise ValueError('Duplicate question in batch')
        # Validate all packets and existing identities before any writes.
        prepared=[]
        from .pyq import PYQPublication
        for k,p in zip(keys,v.records):
            existing=db.get(ReviewBankEntry,k)
            if existing:
                if existing.digest!=p['digest']:raise ValueError('Staged record digest conflict')
                continue
            legacy=db.query(PYQPublication).filter_by(paper=p['paper'].rsplit('/',1)[-1],booklet='A',number=p['number']).first()
            if legacy:raise ValueError('Legacy source-matched publication already exists for this question; review separately')
            prepared.append((k,p,question_from_packet(p)))
        for k,p,q in prepared:
            db.add(q);db.flush()
            if p['diagram']:
                d=p['diagram'];db.add(QuestionMedia(question_id=q.id,sha256=d['sha256'],png_b64=d['png_b64'],alt_en=d['alt_en'],alt_mr=d['alt_mr']))
            db.add(ReviewBankEntry(item_key=k,question_id=q.id,year=p['year'],number=p['number'],digest=p['digest'],
                evidence_status=p['evidence_status'],evidence_json=json.dumps(evidence(p),ensure_ascii=False),staged_by=u.id))
        db.add(Audit(actor_id=u.id,action='stage_private_review_bank',details=json.dumps({'inserted':len(prepared),'received':len(keys)})))
        db.commit()
    except (ValueError,KeyError,TypeError) as err:
        db.rollback();raise HTTPException(422,str(err)[:180])
    except IntegrityError:
        db.rollback();raise HTTPException(409,'Concurrent staging conflict; retry the same batch')
    return {'inserted':len(prepared),'already_staged':len(keys)-len(prepared),'published':0}

@app.get('/api/admin/review-bank')
def list_bank(status:str='pending',year:str='',offset:int=0,limit:int=20,priority:bool=False,u=Depends(admin),db=Depends(db_session)):
    if status not in ('pending','published','withdrawn','all') or year and year not in YEARS:raise HTTPException(422,'Invalid review filter')
    q=db.query(ReviewBankEntry,Question).join(Question,Question.id==ReviewBankEntry.question_id)
    if status=='pending':q=q.filter(Question.reviewed.is_(False),ReviewBankEntry.approved_at.is_(None))
    elif status=='published':q=q.filter(Question.reviewed.is_(True))
    elif status=='withdrawn':q=q.filter(Question.reviewed.is_(False),ReviewBankEntry.approved_at.is_not(None))
    if year:q=q.filter(ReviewBankEntry.year==year)
    if priority:q=q.filter(ReviewBankEntry.evidence_status==DIRECT,~Question.media.has(),~ReviewBankEntry.item_key.in_(EVIDENCE_HOLDS))
    total=q.count()
    ordering=(ReviewBankEntry.year.desc(),ReviewBankEntry.number) if priority else (ReviewBankEntry.year,ReviewBankEntry.number)
    return {'catalog_version':CATALOG_VERSION,'total':total,'rows':[view(e,q) for e,q in q.order_by(*ordering).offset(max(0,offset)).limit(min(50,max(1,limit)))],
            'catalog_records':len(load_catalog(db)['items'])}

@app.get('/api/admin/review-bank/{key}')
def bank_detail(key:str,u=Depends(admin),db=Depends(db_session)):
    e=db.get(ReviewBankEntry,key)
    if not e:raise HTTPException(404,'Review packet not staged')
    return view(e,db.get(Question,e.question_id),True)

class BatchApprovalItem(OwnerApproval):
    model_config=ConfigDict(extra='forbid')
    item_key:str=Field(pattern=r'^20[0-9]{2}:A:(?:[1-9]|[1-9][0-9]|100)$')
    checked_paper:StrictBool
    checked_options_and_text:StrictBool
    checked_final_key:StrictBool
    checked_content_rights:StrictBool
    checked_diagram:StrictBool=False

class BatchApproval(BaseModel):
    model_config=ConfigDict(extra='forbid')
    catalog_version:str
    records:list[BatchApprovalItem]=Field(min_length=1,max_length=25)
    confirm_publication:StrictBool=False

def validate_approval(db,key,v,catalog,batch=False):
    e=db.query(ReviewBankEntry).filter_by(item_key=key).with_for_update().first()
    if not e:raise HTTPException(404,'Review packet not staged')
    q=db.query(Question).filter_by(id=e.question_id).with_for_update().one()
    if key in EVIDENCE_HOLDS:raise HTTPException(409,'Evidence hold: '+EVIDENCE_HOLDS[key]+' Review a corrected packet before publication.')
    if v.digest!=e.digest:raise HTTPException(409,'Review packet changed; reload')
    if not all((v.checked_paper,v.checked_options_and_text,v.checked_final_key,v.checked_content_rights)) or (q.media is not None and not v.checked_diagram):
        raise HTTPException(422,'Explicit paper, text, all options, final key and rights review required; check the diagram when present')
    if e.evidence_status==MIRROR and not official_reference(v.official_key_reference):
        raise HTTPException(422,'Mirror-only key requires an independently checked official MPSC document reference')
    if v.official_key_reference and not official_reference(v.official_key_reference):
        raise HTTPException(422,'Official key reference must be the HTTPS MPSC publisher document')
    # Reconstitute the exact packet from persisted fields, validate every digest.
    p=json.loads(e.evidence_json);p.update(en=q.en,mr=q.mr,options=json.loads(q.options),correct=q.correct,subject=q.subject,exam=q.exam)
    if q.media:
        p['diagram']={'sha256':q.media.sha256,'alt_en':q.media.alt_en,'alt_mr':q.media.alt_mr,'png_b64':q.media.png_b64}
    try:
        if validate_catalog_record(p,catalog)!=key:raise ValueError('Wrong item')
    except (ValueError,TypeError,KeyError) as err:raise HTTPException(409,'Persisted review packet no longer matches its source catalog')
    if batch and (e.evidence_status!=DIRECT or q.media is not None):
        raise HTTPException(422,'Batch review accepts only publisher-viewer text questions; review other records individually')
    if batch and not q.reviewed and e.approved_at:
        raise HTTPException(409,'Withdrawn question requires fresh individual review')
    return e,q,p

def publish_approval(db,u,v,e,q,p,method):
    if q.reviewed:return {'question_id':q.id,'reviewed':True,'already_published':True}
    q.reviewed=True;e.approved_by=u.id;e.approved_at=datetime.utcnow();e.owner_key_reference=v.official_key_reference or p['evidence_url']
    db.add(Audit(actor_id=u.id,action='approve_source_bound_question',details=json.dumps({'item_key':e.item_key,'digest':e.digest,'key_reference':e.owner_key_reference,'owner_attested':True,'method':method})))
    return {'question_id':q.id,'reviewed':True,'already_published':False}

@app.post('/api/admin/review-bank/{key}/approve')
def approve_bank(key:str,v:OwnerApproval,u=Depends(admin),db=Depends(db_session)):
    e,q,p=validate_approval(db,key,v,load_catalog(db))
    result=publish_approval(db,u,v,e,q,p,'individual')
    db.commit();return result

@app.post('/api/admin/review-bank/approve-batch')
def batch_approve(v:BatchApproval,u=Depends(admin),db=Depends(db_session)):
    """Preview or publish exactly the individually attested records; atomic per batch."""
    if v.catalog_version!=CATALOG_VERSION:raise HTTPException(422,'Wrong review catalog version')
    if len({r.item_key for r in v.records})!=len(v.records):raise HTTPException(422,'Duplicate review decision')
    catalog=load_catalog(db);prepared=[]
    # Stable lock order prevents deadlock between overlapping requests.
    for r in sorted(v.records,key=lambda r:r.item_key):
        try:e,q,p=validate_approval(db,r.item_key,r,catalog,batch=True)
        except HTTPException as exc:raise HTTPException(exc.status_code,f'{r.item_key}: {exc.detail}')
        prepared.append((r,e,q,p))
    items=[{'item_key':e.item_key,'question_id':q.id,'digest':e.digest,'already_published':bool(q.reviewed)} for _,e,q,_ in prepared]
    pending=sum(not x['already_published'] for x in items)
    if not v.confirm_publication:
        return {'preview':True,'records':items,'eligible':pending,'already_published':len(items)-pending,'published':0}
    for r,e,q,p in prepared:publish_approval(db,u,r,e,q,p,'offline_individual_attestation')
    db.commit()
    return {'preview':False,'records':items,'eligible':pending,'already_published':len(items)-pending,'published':pending}

@app.get('/api/admin/launch-readiness')
def readiness(u=Depends(admin),db=Depends(db_session)):
    from .accounts import mail_ready
    from .rag import remote_allowed,enabled
    from .main import DB_URL
    from .live_billing import gates
    from .payment_config import test_checkout_configured
    billing=gates(db)
    import os
    rows=db.query(ReviewBankEntry,Question.reviewed).join(Question,Question.id==ReviewBankEntry.question_id).all()
    items=load_catalog(db)['items'];catalog=Counter(x[1] for x in items.values())
    pending=sum(not published for _,published in rows);published=sum(bool(published) for _,published in rows)
    priority=db.query(ReviewBankEntry).join(Question).filter(Question.reviewed.is_(False),ReviewBankEntry.approved_at.is_(None),ReviewBankEntry.evidence_status==DIRECT,~Question.media.has(),~ReviewBankEntry.item_key.in_(EVIDENCE_HOLDS)).count()
    return {'catalog_installed':bool(items),'catalog_total':len(items),'catalog_direct_viewer':catalog[DIRECT],'catalog_mirror_only':catalog[MIRROR],
            'staged':len(rows),'pending_owner_review':pending,'priority_direct_text_pending':priority,'published_source_bound':published,
            'approved_questions_total':db.query(Question).filter_by(reviewed=True).count(),
            'database_postgresql':DB_URL.startswith('postgresql'), 'account_email_configured':mail_ready(),
            'payment_mode':billing['mode'],'live_billing_readiness':billing,'test_checkout_configured':test_checkout_configured(),
            'tutor_local_hybrid':True,'external_ai_enabled':remote_allowed() and bool(os.getenv('GEMINI_API_KEY') or os.getenv('OPENAI_API_KEY')),
            'remote_embeddings_enabled':enabled(),'commercial_launch_approved':billing['ready'],
            'notice':'Live checkout opens only when every readiness check passes.'}
