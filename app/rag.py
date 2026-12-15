"""Review-gated local hybrid retrieval; remote embeddings are optional and off by default."""
import hashlib,json,os,math
from types import SimpleNamespace
from urllib.request import Request,urlopen
from sqlalchemy import Column,String,Text
from fastapi import Depends,HTTPException
from .main import ensure_schema
from .main import Base,engine,app,admin,current_user,db_session,Source,Question
from .local_rag import rank,features,passages

class Embedding(Base):
    __tablename__='rag_embeddings'
    fingerprint=Column(String(64),primary_key=True)
    source_id=Column(String(64),nullable=False,index=True)
    model=Column(String(100),nullable=False)
    vector=Column(Text,nullable=False)
ensure_schema()

def remote_allowed():
    from .free_ai import enabled as free_enabled
    return not free_enabled() and os.getenv('ALLOW_BILLABLE_AI','').lower()=='true'
def enabled():return remote_allowed() and os.getenv('ENABLE_VECTOR_RAG','').lower()=='true' and bool(os.getenv('OPENAI_API_KEY'))
def model():return os.getenv('OPENAI_EMBEDDING_MODEL','text-embedding-3-small')
def fingerprint(s):return hashlib.sha256((model()+'\0'+str(s.id)+'\0'+s.title+'\0'+s.body).encode()).hexdigest()
def embed(texts):
    key=os.getenv('OPENAI_API_KEY')
    if not enabled():raise RuntimeError('Remote vector retrieval disabled')
    req=Request('https://api.openai.com/v1/embeddings',data=json.dumps({'model':model(),'input':[t[:8000] for t in texts],'encoding_format':'float'}).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST')
    with urlopen(req,timeout=20) as response:data=json.load(response)
    result=[x['embedding'] for x in sorted(data['data'],key=lambda x:x['index'])]
    if len(result)!=len(texts) or any(not v or not all(isinstance(x,(float,int)) and math.isfinite(x) for x in v) for v in result):raise ValueError('Invalid embeddings')
    return result

def reviewed_docs(db):
    for s in db.query(Source).filter_by(reviewed=True).order_by(Source.id).yield_per(100):
        yield SimpleNamespace(id=s.id,title=s.title,body=s.body,url=s.url,kind='source',source_reference=s.url or s.title)
    for q in db.query(Question).filter_by(reviewed=True).order_by(Question.id).yield_per(100):
        # A text-only tutor cannot safely answer a figure-dependent question.
        if q.media is not None:continue
        if q.source in ('Original illustrative sample; not official','Archived illustrative sample'):continue
        try:
            opts=json.loads(q.options)
            if not isinstance(opts,list) or len(opts)!=4 or not all(isinstance(o,str) for o in opts) or not 0<=q.correct<4:continue
        except (TypeError,ValueError):continue
        label=opts[q.correct]
        # Keep each language and source provenance, not private raw OCR rows.
        # Answer label is used by offline exact matching only.
        body='\n'.join([q.en,q.mr,q.explanation_en,q.explanation_mr])
        yield SimpleNamespace(id='q'+str(q.id),title=q.en,body=body,url='',kind='question',source_reference=q.source,
            stem_en=q.en,stem_mr=q.mr,correct_option=q.correct,answer_label=label,explanation_en=q.explanation_en,explanation_mr=q.explanation_mr)

def vector_rank(query,docs,db):
    if not enabled():return []
    keyed={fingerprint(s):s for s in docs}
    rows=[e for e in db.query(Embedding).filter_by(model=model()).yield_per(100) if e.fingerprint in keyed]
    if not rows:return []
    try:
        vector=embed([query])[0];norm=math.sqrt(sum(x*x for x in vector))
        scored=[]
        for e in rows:
            other=json.loads(e.vector)
            if len(other)!=len(vector):continue
            den=norm*math.sqrt(sum(x*x for x in other)) if norm else 0
            similarity=sum(x*y for x,y in zip(vector,other))/den if den else 0
            if similarity>=0.53:scored.append((similarity,keyed[e.fingerprint]))
        return [s for _,s in sorted(scored,key=lambda x:x[0],reverse=True)[:8]]
    except Exception as e:
        print('Remote vector retrieval fallback',type(e).__name__)
        return []

def retrieve_hits(query,db):
    # Do not allow remote similarity alone to bypass the local evidence gate.
    hits=rank(query,reviewed_docs(db),limit=8)
    if enabled() and hits and not any(h.exact_question for h in hits):
        remote=vector_rank(query,[h.doc for h in hits],db)
        order={str(s.id):i for i,s in enumerate(remote)}
        hits=sorted(enumerate(hits),key=lambda p:(not p[1].exact_question,-p[1].coverage,-(1/(20+p[0])+(1/(20+order[str(p[1].doc.id)]) if str(p[1].doc.id) in order else 0))))
        hits=[h for _,h in hits]
    # Include all reviewed exact matches within the ranked evidence, to flag
    # conflicting recorded answers; otherwise only the four top references.
    exact=[h for h in hits if h.exact_question]
    return exact if exact else hits[:4]

@app.get('/api/tutor/quota')
def tutor_quota(u=Depends(current_user),db=Depends(db_session)):
    from .entitlements import tutor_quota_status
    return tutor_quota_status(db,u)

@app.get('/api/tutor/status')
def tutor_status(u=Depends(current_user),db=Depends(db_session)):
    from .free_ai import status as free_status
    from .entitlements import tutor_quota_status
    eligible=sum(1 for _ in reviewed_docs(db))
    return {**free_status(),'tutor_quota':tutor_quota_status(db,u),'mode':'local_hybrid','retrieval':'bm25_sparse_char_cosine_rrf','eligible_reviewed_documents':eligible,
            'external_generation_enabled':remote_allowed() and bool(os.getenv('GEMINI_API_KEY') or os.getenv('OPENAI_API_KEY')),
            'external_embeddings_enabled':enabled(),'generative_model_in_local_mode':False,'local_calculation_enabled':True,'live_official_lookup_enabled':True,'live_source_scope':'allowlisted official websites and timestamped feeds'}

@app.post('/api/admin/rag/index')
def index_rag(limit:int=20,remote:bool=False,u=Depends(admin),db=Depends(db_session)):
    cap=min(max(limit,1),50)
    if not remote:
        # Local retrieval computes on demand; warming is not required for
        # correctness. Cache is bounded and content-addressed in process.
        count=0
        for s in reviewed_docs(db):
            for p in passages(s.body):features(p)
            count+=1
            if count>=cap:break
        return {'indexed':count,'mode':'local_cache_warm','external_calls':0}
    if not enabled():raise HTTPException(503,'Remote vector retrieval not enabled or keys unavailable')
    existing={x[0] for x in db.query(Embedding.fingerprint)}
    batch=[]
    for s in reviewed_docs(db):
        if fingerprint(s) not in existing:batch.append(s)
        if len(batch)>=cap:break
    if not batch:return {'indexed':0,'mode':'remote_optional'}
    try:vectors=embed([s.title+'\n'+s.body for s in batch])
    except Exception:raise HTTPException(502,'Embedding provider unavailable')
    for s,v in zip(batch,vectors):db.add(Embedding(fingerprint=fingerprint(s),source_id=str(s.id),model=model(),vector=json.dumps(v)))
    db.commit();return {'indexed':len(batch),'mode':'remote_optional'}
