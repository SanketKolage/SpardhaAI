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
