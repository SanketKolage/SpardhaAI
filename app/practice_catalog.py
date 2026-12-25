"""Private deterministic practice staging and exact-batch owner review."""
import json
from fastapi import Depends,HTTPException
from pydantic import BaseModel,Field
from .main import app,admin,db_session,Question,User,Audit
from .practice_catalog_logic import CATALOG,MARKER,catalog,canonical,batch_digest
from .question_generation import fingerprint
from . import practice_patterns, mains_patterns

CATALOGS={CATALOG:catalog,practice_patterns.CATALOG:practice_patterns.catalog,mains_patterns.CATALOG:mains_patterns.catalog}

def selected(catalog_id):
    if catalog_id not in CATALOGS:raise HTTPException(422,"Unknown practice catalog")
    return CATALOGS[catalog_id]()

def lock_owner(db):
    if not db.query(User).filter_by(is_admin=True).order_by(User.id).with_for_update().first():
        raise HTTPException(409,'Administrator not configured')

def expected(catalog_id=CATALOG):
    return {row['fingerprint']:canonical(row) for row in selected(catalog_id)}

def actual(q):
    try:
        return canonical(dict(subject=q.subject,exam=q.exam,en=q.en,mr=q.mr,options=json.loads(q.options),
            correct=q.correct,explanation_en=q.explanation_en,explanation_mr=q.explanation_mr,source=q.source))
    except Exception:
        return None

def exact(q,rows):
    a=actual(q)
    return a is not None and a==rows.get(fingerprint(q.en,q.mr))

def query(db,catalog_id=CATALOG):
    return db.query(Question).filter(Question.source.endswith("; catalog="+catalog_id))

@app.post('/api/admin/practice-catalog/stage')
def stage(catalog_id:str=CATALOG,u=Depends(admin),db=Depends(db_session)):
    lock_owner(db)
    candidates=selected(catalog_id)
    known={fingerprint(en,mr) for en,mr in db.query(Question.en,Question.mr).yield_per(200)}
    created=0
    for row in candidates:
        if row['fingerprint'] in known:continue
        q=canonical(row);q['options']=json.dumps(q['options'],ensure_ascii=False)
        db.add(Question(**q,reviewed=False));known.add(row['fingerprint']);created+=1
    if created:db.add(Audit(actor_id=u.id,action='stage_original_catalog',details=json.dumps({'catalog':catalog_id,'created':created})))
    db.commit()
    return {'catalog':catalog_id,'total':len(candidates),'created':created,'reviewed':False}

@app.get('/api/admin/practice-catalog/preview')
def preview(catalog_id:str=CATALOG,u=Depends(admin),db=Depends(db_session)):
    rows=expected(catalog_id)
    records=query(db,catalog_id).order_by(Question.id).all()
    valid=[q for q in records if exact(q,rows)]
    batch=[dict(id=q.id,**actual(q)) for q in valid if not q.reviewed][:20]
    return {'catalog':catalog_id,'catalog_total':len(rows),'staged':len(valid),'approved':sum(q.reviewed for q in valid),
            'held_modified':len(records)-len(valid),'questions':batch,'digest':batch_digest(batch)}

class Approval(BaseModel):
    catalog_id:str=CATALOG
    ids:list[int]=Field(min_length=1,max_length=20)
    digest:str=Field(min_length=64,max_length=64)
    checked_bilingual:bool
    checked_solution:bool
    confirmed_not_official:bool

@app.post('/api/admin/practice-catalog/approve')
def approve(v:Approval,u=Depends(admin),db=Depends(db_session)):
    if not all((v.checked_bilingual,v.checked_solution,v.confirmed_not_official)):
        raise HTTPException(422,'Explicit checks are required')
    if len(set(v.ids))!=len(v.ids):raise HTTPException(422,'Duplicate IDs')
    lock_owner(db)
    rows=expected(v.catalog_id)
    found=query(db,v.catalog_id).filter(Question.id.in_(v.ids)).with_for_update().all()
    byid={q.id:q for q in found}
    if len(found)!=len(v.ids) or any(q.reviewed or not exact(q,rows) for q in found):
        raise HTTPException(409,'Batch changed; preview again')
    batch=[dict(id=i,**actual(byid[i])) for i in v.ids]
    if batch_digest(batch)!=v.digest:raise HTTPException(409,'Batch changed; preview again')
    for q in found:q.reviewed=True
    db.add(Audit(actor_id=u.id,action='approve_original_catalog_batch',details=json.dumps({'catalog':v.catalog_id,'ids':v.ids,'digest':v.digest})))
    db.commit()
    return {'approved':len(found),'official_pyq':False}
