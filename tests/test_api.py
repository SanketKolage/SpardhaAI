import os
os.environ['DATABASE_URL']='sqlite:///./test_spardhaai_api.db'
os.environ['SECRET_KEY']='testing-only-static-secret-not-used-in-production'
os.environ['ADMIN_EMAILS']='admin@example.com'
from fastapi.testclient import TestClient
from app.main import app, Base, engine, SessionLocal, Question, SAMPLES, User
import json
import pytest
@pytest.fixture(autouse=True)
def fresh():
    from app.main import rate
    rate.clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        for subject,en,mr,options,correct,ex_en,ex_mr in SAMPLES:
            db.add(Question(subject=subject,en=en,mr=mr,options=json.dumps(options),correct=correct,explanation_en=ex_en,explanation_mr=ex_mr,exam="All MPSC",reviewed=False))
        db.commit()
    yield
@pytest.fixture
def client():return TestClient(app)
def reg(c,email):
    r=c.post('/api/auth/register',json={'email':email,'name':'Test Student','password':'GoodPassword1234'})
    assert r.status_code==200,r.text
    if email=='admin@example.com':
        with SessionLocal() as db:
            u=db.query(User).filter_by(email=email).one(); u.is_admin=True; db.commit()
    return {'Authorization':'Bearer '+r.json()['token']}
def test_auth_and_student_isolation(client):
    h1=reg(client,'one@example.com');h2=reg(client,'two@example.com')
    assert client.post('/api/auth/login',json={'email':'one@example.com','password':'wrong-password'}).status_code==401
    qs=client.get('/api/questions?demo=true',headers=h1).json()['questions']
    r=client.post('/api/attempts',json={'question_id':qs[0]['id'],'selected':1},headers=h1)
    assert r.status_code==200 and r.json()['correct'] is True
    assert client.get('/api/analytics',headers=h1).json()['attempted']==1
    assert client.get('/api/analytics',headers=h2).json()['attempted']==0
    assert client.get('/api/questions?demo=true').status_code==401
    assert client.get('/api/admin/overview',headers=h1).status_code==403

def test_plan_and_source_review(client):
    h=reg(client,'student@example.com');adm=reg(client,'admin@example.com')
    p=client.post('/api/plan/generate',json={'hours':3},headers=h).json()
    assert sum(task['minutes'] for task in p)==180
    assert client.patch('/api/plan/'+str(p[0]['id']),headers=adm).status_code==404
    assert client.patch('/api/plan/'+str(p[0]['id']),headers=h).json()['done'] is True
    assert client.post('/api/admin/sources',json={'title':'Test document','body':'A sufficiently long verified text about geography and the Godavari river.'},headers=h).status_code==403
    r=client.post('/api/admin/sources',json={'title':'Test document','body':'A sufficiently long verified text about geography and the Godavari river.'},headers=adm)
    assert r.status_code==200
    assert client.post('/api/tutor',json={'question':'What is Godavari?'},headers=h).json()['mode']=='no_verified_sources'
    sid=r.json()['id'];client.patch(f'/api/admin/sources/{sid}/review',headers=adm)
    assert client.post('/api/tutor',json={'question':'What is Godavari?'},headers=h).json()['mode']=='source_excerpt'

def test_billing_disabled_without_credentials(client):
    h=reg(client,'billing@example.com')
    assert client.post('/api/billing/order',json={'plan':'premium'},headers=h).status_code==503
    assert client.get('/api/billing/status',headers=h).json()['active'] is False
    assert client.post('/api/billing/order',json={'plan':'gold'},headers=h).status_code==422

def test_reviewed_question_workflow_and_live_key_rejection(client,monkeypatch):
    h=reg(client,'admin@example.com')
    draft={'subject':'Polity','exam':'Group B','en':'Which amendment created Panchayat constitutional status?','mr':'पंचायतींना घटनात्मक दर्जा कोणत्या घटनादुरुस्तीने मिळाला?','options':['42nd','73rd','74th','44th'],'correct':1,'explanation_en':'The 73rd Amendment.','explanation_mr':'७३ वी घटनादुरुस्ती.','source':'Verified original educational explanation'}
    r=client.post('/api/admin/questions',json=draft,headers=h)
    assert r.status_code==200 and r.json()['reviewed'] is False
    qid=r.json()['id']
    assert client.patch(f'/api/admin/questions/{qid}/review',headers=h).json()['reviewed'] is True
    monkeypatch.setenv('RAZORPAY_KEY_ID','rzp_live_disallowed')
    monkeypatch.setenv('RAZORPAY_KEY_SECRET','dummy-not-a-real-secret')
    assert client.post('/api/billing/order',json={'plan':'premium'},headers=h).status_code==403

def test_no_self_admin(client):
    r=client.post("/api/auth/register",json={"email":"admin@example.com","name":"Unverified","password":"GoodPassword1234"})
    assert r.json()["user"]["is_admin"] is False

def test_draft_isolation_mock_deadline_and_idempotency(client):
    from app.features import MockSession
    from datetime import datetime,timedelta
    h=reg(client,'student@example.com');adm=reg(client,'admin@example.com')
    assert client.get('/api/questions',headers=h).json()['questions']==[]
    r=client.post('/api/mocks',headers=h,json={'demo':True,'count':3})
    assert r.status_code==200,r.text
    m=r.json();assert len(m['questions'])==3
    assert all('correct' not in q for q in m['questions'])
    assert client.get(f"/api/mocks/{m['id']}",headers=adm).status_code==404
    answer={str(m['questions'][0]['id']):1}
    first=client.post(f"/api/mocks/{m['id']}/submit",headers=h,json={'answers':answer})
    assert first.status_code==200 and first.json()['answered']==1
    again=client.post(f"/api/mocks/{m['id']}/submit",headers=h,json={'answers':{}})
    assert again.json()==first.json()
    assert client.get('/api/analytics',headers=h).json()['attempted']==1
    m2=client.post('/api/mocks',headers=h,json={'demo':True,'count':3}).json()
    with SessionLocal() as db:
        db.get(MockSession,m2['id']).deadline=datetime.utcnow()-timedelta(seconds=1);db.commit()
    r=client.post(f"/api/mocks/{m2['id']}/submit",headers=h,json={'answers':{str(m2['questions'][0]['id']):0}})
    assert r.json()['expired'] and r.json()['answered']==0

def test_private_import_and_dedup(client):
    h=reg(client,'student@example.com');adm=reg(client,'admin@example.com')
    page={'source':'MPSC sample.pdf','exam':'MPSC','year':'2025','page':1,'kind':'paper','method':'needs_ocr','text':''}
    assert client.post('/api/admin/import/pages',headers=h,json={'pages':[page]}).status_code==403
    assert client.post('/api/admin/import/pages',headers=adm,json={'pages':[page]}).json()['inserted']==1
    page['method']='ocr_review';page['text']='Draft OCR, not verified'
    assert client.post('/api/admin/import/pages',headers=adm,json={'pages':[page]}).json()['inserted']==0
    result=client.get('/api/admin/import/pages',headers=adm).json()
    assert result['total']==1 and result['pages'][0]['method']=='ocr_review'
    assert client.get('/api/questions',headers=h).json()['questions']==[]

def test_owner_claim_and_saved_mock(client,monkeypatch):
    from app.features import MockSession
    from datetime import datetime,timedelta
    h=reg(client,'owner@example.com')
    assert client.post('/api/auth/claim-owner',headers=h,json={'code':'a'*40}).status_code==404
    monkeypatch.setenv('OWNER_EMAIL','owner@example.com')
    monkeypatch.setenv('OWNER_SETUP_TOKEN','a'*40)
    assert client.post('/api/auth/claim-owner',headers=h,json={'code':'b'*40}).status_code==403
    assert client.post('/api/auth/claim-owner',headers=h,json={'code':'a'*40}).json()['is_admin']
    assert client.post('/api/auth/claim-owner',headers=h,json={'code':'a'*40}).status_code==409
    m=client.post('/api/mocks',headers=h,json={'demo':True,'count':2}).json()
    q=m['questions'][0]['id']
    assert client.post(f"/api/mocks/{m['id']}/answer",headers=h,json={'question_id':q,'selected':2}).json()['saved']
    assert client.get(f"/api/mocks/{m['id']}",headers=h).json()['answers']=={str(q):2}
    with SessionLocal() as db:
        db.get(MockSession,m['id']).deadline=datetime.utcnow()-timedelta(seconds=1);db.commit()
    assert client.post(f"/api/mocks/{m['id']}/submit",headers=h,json={'answers':{}}).json()['answered']==1

def test_test_order_captured_payment_and_replay(client,monkeypatch):
    import importlib,io,hashlib,hmac
    main=importlib.import_module('app.main')
    monkeypatch.setenv('RAZORPAY_KEY_ID','rzp_test_fake')
    monkeypatch.setenv('RAZORPAY_KEY_SECRET','test-secret')
    h=reg(client,'payer@example.com');other=reg(client,'other@example.com')
    calls=[]
    def fake(req,timeout):
        if req.full_url.endswith('/orders'):
            calls.append(1)
            return io.BytesIO(json.dumps({'id':'order_Test'+str(len(calls))}).encode())
        return io.BytesIO(json.dumps({'id':'pay_Test','order_id':'order_Test1','status':'captured','amount':14900,'currency':'INR'}).encode())
    monkeypatch.setattr(main,'urlopen',fake)
    assert client.post('/api/billing/order',headers=h,json={'plan':'premium'}).json()['amount']==14900
    data={'order_id':'order_Test1','payment_id':'pay_Test','signature':hmac.new(b'test-secret',b'order_Test1|pay_Test',hashlib.sha256).hexdigest()}
    assert client.post('/api/billing/verify',headers=other,json=data).status_code==404
    result=client.post('/api/billing/verify',headers=h,json=data)
    assert result.status_code==200,result.text
    assert result.json()['plan']=='premium'
    assert client.post('/api/billing/verify',headers=h,json=data).json()==result.json()
    assert client.post('/api/billing/order',headers=h,json={'plan':'pro'}).status_code==200
    assert client.get('/api/billing/status',headers=h).json()['plan']=='premium'

def test_candidate_review_queue_and_vector_disabled(client):
    h=reg(client,'student@example.com');adm=reg(client,'admin@example.com')
    candidate={'source':'MPSC Group C.pdf','page':3,'number':1,'raw_bilingual_question':'Unverified sample text for draft review.','suggested_answer_index':None}
    assert client.post('/api/admin/import/candidates',headers=h,json={'candidates':[candidate]}).status_code==403
    assert client.post('/api/admin/import/candidates',headers=adm,json={'candidates':[candidate]}).json()['inserted']==1
    cid=client.get('/api/admin/import/candidates',headers=adm).json()['candidates'][0]['id']
    draft={'subject':'Polity','exam':'Group C','en':'An example draft question?','mr':'नमुना मसुदा प्रश्न कोणता?', 'options':['One','Two','Three','Four'],'correct':0,'explanation_en':'Example draft explanation.','explanation_mr':'मसुदा स्पष्टीकरण.','source':'MPSC Group C.pdf page 3'}
    x=client.post(f'/api/admin/import/candidates/{cid}/convert',headers=adm,json=draft)
    assert x.status_code==200 and x.json()['reviewed'] is False
    assert client.get('/api/questions?exam=Group%20C',headers=h).json()['questions']==[]
    assert client.get('/api/admin/import/candidates',headers=adm).json()['total']==0
    assert client.post('/api/admin/rag/index',headers=adm).status_code==503

def test_optional_vector_index_uses_only_reviewed_sources(client,monkeypatch):
    import app.rag as rag
    h=reg(client,'student@example.com');adm=reg(client,'admin@example.com')
    monkeypatch.setenv('ENABLE_VECTOR_RAG','true')
    monkeypatch.setenv('OPENAI_API_KEY','fake-for-test')
    monkeypatch.setattr(rag,'embed',lambda texts:[[1.0,0.0] for _ in texts])
    source=client.post('/api/admin/sources',headers=adm,json={'title':'River geography','body':'The Godavari is a major river of Maharashtra.'}).json()
    assert client.post('/api/admin/rag/index',headers=adm).json()['indexed']==0
    client.patch('/api/admin/sources/'+str(source['id'])+'/review',headers=adm)
    assert client.post('/api/admin/rag/index',headers=adm).json()['indexed']==1
    assert client.post('/api/admin/rag/index',headers=adm).json()['indexed']==0
    from app.main import retrieve
    with SessionLocal() as db:
        assert retrieve('अन्य शब्द',db)[0].id==source['id']

def test_short_lived_write_only_ingestion(client,monkeypatch):
    import time
    page={'source':'MPSC sample.pdf','exam':'MPSC','year':'2025','page':1,'kind':'paper','method':'text','text':'Unverified'}
    assert client.post('/api/import-setup',json={'pages':[page]}).status_code==404
    monkeypatch.setenv('INGEST_SETUP_TOKEN','t'*40)
    monkeypatch.setenv('INGEST_SETUP_EXPIRES',str(time.time()+60))
    assert client.post('/api/import-setup',json={'pages':[page]}).status_code==403
    h={'X-Ingest-Token':'t'*40}
    assert client.post('/api/import-setup',headers=h,json={'pages':[page]}).json()['pages_inserted']==1
    assert client.post('/api/import-setup',headers=h,json={'pages':[page]}).json()['pages_inserted']==0
    assert client.get('/api/admin/import/pages',headers=h).status_code==401
    monkeypatch.setenv('INGEST_SETUP_EXPIRES','0')
    assert client.post('/api/import-setup',headers=h,json={'pages':[page]}).status_code==404
