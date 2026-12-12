"""Optional OpenAI embeddings with reviewed-only lexical/vector fusion.
Disabled unless explicitly enabled by the owner; no requests made with no key.
"""
import hashlib,json,os,math
from urllib.request import Request,urlopen
from sqlalchemy import Column,String,Text
from fastapi import Depends,HTTPException
from .main import Base,engine,app,admin,db_session,Source,Question
class Embedding(Base):
    __tablename__='rag_embeddings'
    fingerprint=Column(String(64),primary_key=True)
    source_id=Column(String(64),nullable=False,index=True)
    model=Column(String(100),nullable=False)
    vector=Column(Text,nullable=False)
Base.metadata.create_all(engine)

def enabled():return os.getenv('ENABLE_VECTOR_RAG','').lower()=='true' and bool(os.getenv('OPENAI_API_KEY'))
def model():return os.getenv('OPENAI_EMBEDDING_MODEL','text-embedding-3-small')
def fingerprint(s):return hashlib.sha256((model()+'\0'+str(s.id)+'\0'+s.title+'\0'+s.body).encode()).hexdigest()
def embed(texts):
    key=os.getenv('OPENAI_API_KEY')
    if not enabled():raise RuntimeError('Vector retrieval disabled')
    req=Request('https://api.openai.com/v1/embeddings',data=json.dumps({'model':model(),'input':[t[:8000] for t in texts],'encoding_format':'float'}).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST')
    with urlopen(req,timeout=20) as response:data=json.load(response)
    result=[x['embedding'] for x in sorted(data['data'],key=lambda x:x['index'])]
    if len(result)!=len(texts) or any(not v or not all(isinstance(x,(float,int)) and math.isfinite(x) for x in v) for v in result):raise ValueError('Invalid embeddings')
    return result

def reviewed_docs(db):
    from types import SimpleNamespace
    for s in db.query(Source).filter_by(reviewed=True).yield_per(100):yield s
    for q in db.query(Question).filter_by(reviewed=True).yield_per(100):
        yield SimpleNamespace(id='q'+str(q.id),title=q.en,body=q.en+'\n'+q.mr+'\n'+q.explanation_en+'\n'+q.explanation_mr+'\nSource: '+q.source,url='')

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
            den=norm*math.sqrt(sum(x*x for x in other))
            similarity=sum(x*y for x,y in zip(vector,other))/den if den else 0
            if similarity>=0.53:scored.append((similarity,keyed[e.fingerprint]))
        return [s for _,s in sorted(scored,key=lambda x:x[0],reverse=True)[:8]]
    except Exception as e:
        print('Vector retrieval fallback',type(e).__name__)
        return []

@app.post('/api/admin/rag/index')
def index_rag(limit:int=20,u=Depends(admin),db=Depends(db_session)):
    if not enabled():raise HTTPException(503,'Vector retrieval not enabled or keys unavailable')
    existing={x[0] for x in db.query(Embedding.fingerprint)}
    batch=[s for s in reviewed_docs(db) if fingerprint(s) not in existing][:min(max(limit,1),50)]
    if not batch:return {'indexed':0}
    try:vectors=embed([s.title+'\n'+s.body for s in batch])
    except Exception:raise HTTPException(502,'Embedding provider unavailable')
    for s,v in zip(batch,vectors):db.add(Embedding(fingerprint=fingerprint(s),source_id=str(s.id),model=model(),vector=json.dumps(v)))
    db.commit();return {'indexed':len(batch)}
