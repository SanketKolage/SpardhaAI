"""Synthetic only: seed, verify restored database and exercise concurrent reads."""
import os,sys,time,json,statistics,concurrent.futures
from urllib.parse import urlsplit
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
dsn=os.environ['SPARDHAAI_DRILL_DATABASE_URL']
url=urlsplit(dsn)
if url.hostname not in ('localhost','127.0.0.1') or url.path not in ('/spardhaai_test','/spardhaai_restore') or url.scheme!='postgresql+psycopg':
    raise SystemExit('Refusing to use non-disposable PostgreSQL instance')
os.environ['DATABASE_URL']=dsn
os.environ['SECRET_KEY']='synthetic-drill-only-stable-secret-1234567890'
os.environ['ENABLE_OFFICIAL_FEEDS']='false'
from app.main import app,Base,engine,SessionLocal,User,Question,Attempt,PlanTask,Subscription
from app.operations import schema_status
from fastapi.testclient import TestClient

def verify():
    assert schema_status()['ok']
    c=TestClient(app)
    h=c.post('/api/auth/login',json={'email':'restore-drill@example.test','password':'RestoreTestPassword123'});assert h.status_code==200,h.text
    headers={'Authorization':'Bearer '+h.json()['token']}
    assert c.get('/api/health').json()['status']=='ok'
    a=c.get('/api/analytics',headers=headers).json();assert a['attempted']>=1
    assert c.get('/api/me',headers=headers).json()['name']=='Synthetic Restore Drill'
    def request(_):
        start=time.perf_counter();r=c.get('/api/questions',headers=headers)
        assert r.status_code==200 and r.json()['questions'];return (time.perf_counter()-start)*1000
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:timings=list(pool.map(request,range(40)))
    print(json.dumps({'status':'PASS','synthetic_concurrent_reads':len(timings),'p95_ms':round(sorted(timings)[37],1),'database':'postgresql','schema_ok':True}))
if sys.argv[1]=='seed':
    c=TestClient(app)
    with SessionLocal() as db:
        q=Question(subject='History',exam='All MPSC',en='Synthetic restore drill only',mr='केवळ कृत्रिम चाचणी',options=json.dumps(['1','2','3','4']),correct=1,explanation_en='Synthetic',explanation_mr='चाचणी',source='Synthetic restore drill; not official',reviewed=True);db.add(q);db.commit();qid=q.id
    r=c.post('/api/auth/register',json={'email':'restore-drill@example.test','name':'Synthetic Restore Drill','password':'RestoreTestPassword123'});assert r.status_code==200,r.text
    h={'Authorization':'Bearer '+r.json()['token']}
    assert c.post('/api/attempts',headers=h,json={'question_id':qid,'selected':1}).status_code==200
    assert c.post('/api/plan/generate',headers=h,json={'hours':1}).status_code==200
    verify()
elif sys.argv[1]=='verify':verify()
else:raise SystemExit('seed or verify required')
