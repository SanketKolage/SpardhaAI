"""Short-lived, write-only import capability for owner-authorized bulk staging.
No administrator session or user data access is granted. Default is disabled.
"""
import os,hmac,json,time,hashlib
from pathlib import Path
from fastapi import Depends,Header,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field
from .main import ensure_schema
from .main import app,db_session,Base,engine
from .features import PageInput,CandidateInput,ImportPage,Candidate
from sqlalchemy import Column,Integer,String,DateTime
from datetime import datetime

class ImportReceipt(Base):
    __tablename__='import_receipts'
    id=Column(Integer,primary_key=True)
    pages=Column(Integer,nullable=False)
    candidates=Column(Integer,nullable=False)
    created_at=Column(DateTime,default=datetime.utcnow)
ensure_schema()

def setup_enabled():
    try:return len(os.getenv('INGEST_SETUP_TOKEN',''))>=32 and time.time()<float(os.getenv('INGEST_SETUP_EXPIRES','0'))
    except ValueError:return False

def verify_setup(x_ingest_token:str|None=Header(default=None)):
    if not setup_enabled():raise HTTPException(404,'Setup import disabled')
    if not x_ingest_token or not hmac.compare_digest(x_ingest_token,os.getenv('INGEST_SETUP_TOKEN','')):raise HTTPException(403,'Import authorization denied')

class Batch(BaseModel):
    pages:list[PageInput]=Field(default_factory=list,max_length=50)
    candidates:list[CandidateInput]=Field(default_factory=list,max_length=50)

@app.get('/import-setup',include_in_schema=False)
def import_setup_page():
    if not setup_enabled():raise HTTPException(404,'Setup import disabled')
    return FileResponse(Path(__file__).resolve().parents[1]/'static'/'import-setup.html',headers={'Cache-Control':'no-store'})

@app.post('/api/import-setup',dependencies=[Depends(verify_setup)],include_in_schema=False)
def run_import(v:Batch,db=Depends(db_session)):
    pcount=ccount=0
    for p in v.pages:
        fp=hashlib.sha256(f'{p.source}:{p.page}'.encode()).hexdigest()
        old=db.query(ImportPage).filter_by(fingerprint=fp).first()
        if old:
            if old.status=='pending' and old.method=='needs_ocr' and p.method!='needs_ocr':old.method=p.method;old.text=p.text
            continue
        db.add(ImportPage(**p.model_dump(),fingerprint=fp));db.flush();pcount+=1
    for c in v.candidates:
        if c.evidence:raise HTTPException(422,'Structured evidence requires authenticated administrator import')
        if not(c.question or c.raw_bilingual_question):continue
        raw=c.model_dump();raw.pop('evidence',None);fp=hashlib.sha256(json.dumps(raw,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        if db.query(Candidate).filter_by(fingerprint=fp).first():continue
        db.add(Candidate(fingerprint=fp,source=c.source,page=c.page,payload=json.dumps(raw,ensure_ascii=False)));db.flush();ccount+=1
    db.add(ImportReceipt(pages=pcount,candidates=ccount));db.commit()
    return {'pages_inserted':pcount,'candidates_inserted':ccount}
