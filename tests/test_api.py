import os
test_db=os.getenv('SPARDHAAI_TEST_DATABASE_URL','')
if test_db:
    from urllib.parse import urlsplit
    u=urlsplit(test_db)
    assert u.hostname in ('127.0.0.1','localhost') and u.path=='/spardhaai_test' and u.scheme=='postgresql+psycopg','Refuse destructive test on non-disposable DB'
os.environ['DATABASE_URL']=test_db or 'sqlite:///./test_spardhaai_api.db'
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
    assert client.post('/api/tutor',json={'question':'What is Godavari?'},headers=h).json()['mode']=='local_source_excerpt'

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
            return io.BytesIO(json.dumps({'id':'order_Test'+str(len(calls)),'amount':json.loads(req.data)['amount'],'currency':'INR'}).encode())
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
    assert client.post('/api/admin/rag/index?remote=true',headers=adm).status_code==503
    assert client.post('/api/admin/rag/index',headers=adm).json()['external_calls']==0

def test_optional_vector_index_uses_only_reviewed_sources(client,monkeypatch):
    import app.rag as rag
    h=reg(client,'student@example.com');adm=reg(client,'admin@example.com')
    monkeypatch.setenv('ENABLE_VECTOR_RAG','true')
    monkeypatch.setenv('ALLOW_BILLABLE_AI','true')
    monkeypatch.setenv('OPENAI_API_KEY','fake-for-test')
    monkeypatch.setattr(rag,'embed',lambda texts:[[1.0,0.0] for _ in texts])
    source=client.post('/api/admin/sources',headers=adm,json={'title':'River geography','body':'The Godavari is a major river of Maharashtra.'}).json()
    assert client.post('/api/admin/rag/index?remote=true',headers=adm).json()['indexed']==0
    client.patch('/api/admin/sources/'+str(source['id'])+'/review',headers=adm)
    assert client.post('/api/admin/rag/index?remote=true',headers=adm).json()['indexed']==1
    assert client.post('/api/admin/rag/index?remote=true',headers=adm).json()['indexed']==0
    from app.main import retrieve
    with SessionLocal() as db:
        assert retrieve('अन्य शब्द',db)==[]
        assert retrieve('गोदावरी',db)[0].id==source['id']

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

def test_session_logout_password_change_and_idempotent_attempts(client):
    h=reg(client,'student@example.com')
    second=client.post('/api/auth/login',json={'email':'student@example.com','password':'GoodPassword1234'}).json()['token']
    q=client.get('/api/questions?demo=true',headers=h).json()['questions'][0]
    data={'question_id':q['id'],'selected':1,'nonce':'practice123_test'}
    assert client.post('/api/attempts',headers=h,json=data).status_code==200
    assert client.post('/api/attempts',headers=h,json=data).status_code==200
    assert client.get('/api/analytics',headers=h).json()['attempted']==1
    assert client.post('/api/attempts',headers=h,json={**data,'selected':0}).status_code==409
    assert client.post('/api/auth/password/change',headers=h,json={'current_password':'wrong-password','password':'NewPassword123456'}).status_code==400
    r=client.post('/api/auth/password/change',headers=h,json={'current_password':'GoodPassword1234','password':'NewPassword123456'})
    assert r.status_code==200,r.text
    assert client.get('/api/me',headers=h).status_code==401
    assert client.get('/api/me',headers={'Authorization':'Bearer '+second}).status_code==401
    h2={'Authorization':'Bearer '+r.json()['token']}
    assert client.get('/api/me',headers=h2).status_code==200
    assert client.post('/api/auth/logout',headers=h2).json()['signed_out']
    assert client.get('/api/me',headers=h2).status_code==401

def test_email_verification_reset_expiry_and_replay(client,monkeypatch):
    from app import accounts
    from datetime import datetime,timedelta
    h=reg(client,'email@example.com')
    assert client.get('/api/account/status',headers=h).json()=={'email_verified':False,'email_service_available':False}
    assert client.post('/api/auth/password/forgot',json={'email':'email@example.com'}).status_code==503
    monkeypatch.setenv('RESEND_API_KEY','test-only')
    monkeypatch.setenv('SMTP_FROM','help@example.com')
    monkeypatch.setenv('APP_PUBLIC_URL','https://spardhaai.example.com')
    messages=[]
    monkeypatch.setattr(accounts,'send_mail',lambda email,purpose,code:messages.append((email,purpose,code)))
    assert client.post('/api/auth/email/request',headers=h).status_code==200
    assert messages[-1][1]=='verify'
    code=messages[-1][2]
    assert client.post('/api/auth/email/verify',json={'code':code}).json()['verified']
    assert client.post('/api/auth/email/verify',json={'code':code}).status_code==400
    assert client.get('/api/account/status',headers=h).json()['email_verified']
    known=client.post('/api/auth/password/forgot',json={'email':'email@example.com'})
    unknown=client.post('/api/auth/password/forgot',json={'email':'unknown@example.com'})
    assert known.json()==unknown.json()
    code=messages[-1][2]
    assert client.post('/api/auth/password/reset',json={'code':code,'password':'ResetPassword1234'}).status_code==200
    assert client.post('/api/auth/password/reset',json={'code':code,'password':'OtherPassword1234'}).status_code==400
    assert client.get('/api/me',headers=h).status_code==401
    assert client.post('/api/auth/login',json={'email':'email@example.com','password':'ResetPassword1234'}).status_code==200
    with SessionLocal() as db:
        from app.accounts import Challenge,digest
        c=db.get(Challenge,digest(code));c.consumed_at=None;c.expires_at=datetime.utcnow()-timedelta(seconds=1);db.commit()
    assert client.post('/api/auth/password/reset',json={'code':code,'password':'OtherPassword1234'}).status_code==400

def test_candidate_search_pagination_rejection_and_source_withdrawal(client):
    h=reg(client,'student@example.com');adm=reg(client,'admin@example.com')
    c=[{'source':f'MPSC paper {n}.pdf','page':1,'question':f'Unverified question number {n}'} for n in range(30)]
    assert client.post('/api/admin/import/candidates',headers=adm,json={'candidates':c}).json()['inserted']==30
    second=client.get('/api/admin/import/candidates?offset=25',headers=adm).json()
    assert len(second['candidates'])==5 and second['total']==30
    cid=second['candidates'][0]['id']
    assert client.get(f'/api/admin/import/candidates/{cid}',headers=h).status_code==403
    assert client.patch(f'/api/admin/import/candidates/{cid}/status',headers=adm,json={'status':'rejected'}).json()['status']=='rejected'
    assert client.get('/api/admin/import/candidates?status=rejected',headers=adm).json()['total']==1
    assert client.patch(f'/api/admin/import/candidates/{cid}/status',headers=adm,json={'status':'pending'}).status_code==200
    assert client.get('/api/admin/import/candidates?search=paper%2029',headers=adm).json()['total']==1
    r=client.post('/api/admin/sources',headers=adm,json={'title':'Godavari','body':'Godavari runs through many districts in Maharashtra.'})
    sid=r.json()['id']
    assert client.patch(f'/api/admin/sources/{sid}/review',headers=adm).status_code==200
    assert client.get(f'/api/admin/sources/{sid}',headers=h).status_code==403
    assert client.patch(f'/api/admin/sources/{sid}/unpublish',headers=adm).json()['reviewed'] is False
    assert client.post('/api/tutor',headers=h,json={'question':'Godavari'}).json()['mode']=='no_verified_sources'
    assert client.patch(f'/api/admin/sources/{sid}',headers=adm,json={'title':'Revised source','body':'A revised educational text for review.'}).json()['reviewed'] is False
    q=client.get('/api/questions?demo=true',headers=h).json()['questions'][0]
    assert client.patch(f"/api/admin/questions/{q['id']}/review",headers=adm).status_code==422

@pytest.mark.parametrize('alias',[False,True])
def test_signed_test_webhook_capture_refund_and_duplicate(client,monkeypatch,alias):
    from app import main,billing_ops
    import hmac,hashlib,io
    prefix='RAZORPAY_LIVE_' if alias else 'RAZORPAY_'
    for suffix in ('KEY_ID','KEY_SECRET','WEBHOOK_SECRET'):
        for pfx in ('RAZORPAY_','RAZORPAY_LIVE_'):monkeypatch.delenv(pfx+suffix,raising=False)
    monkeypatch.setenv('SPARDHAAI_PAYMENT_MODE','test')
    monkeypatch.setenv('ENABLE_LIVE_CHECKOUT','false')
    for suffix,value in {'KEY_ID':'rzp_test_fake','KEY_SECRET':'test-secret','WEBHOOK_SECRET':'webhook-secret'}.items():monkeypatch.setenv(prefix+suffix,value)
    h=reg(client,'payer@example.com');other=reg(client,'other@example.com')
    assert client.get('/api/billing/status',headers=h).json()['checkout_available']
    from app import live_billing
    assert not live_billing.configured()
    monkeypatch.setattr(main,'urlopen',lambda r,timeout:io.BytesIO(b'{"id":"order_Example","amount":14900,"currency":"INR"}'))
    assert client.post('/api/billing/order',headers=h,json={'plan':'premium'}).status_code==200
    payment={'id':'pay_Example','order_id':'order_Example','status':'captured','amount':14900,'currency':'INR'}
    monkeypatch.setattr(billing_ops,'fetch_payment',lambda pid:payment)
    def send(event,event_id,sig=None):
        raw=json.dumps(event).encode()
        return client.post('/api/billing/webhook',content=raw,headers={'X-Razorpay-Signature':sig or hmac.new(b'webhook-secret',raw,hashlib.sha256).hexdigest(),'X-Razorpay-Event-Id':event_id})
    event={'event':'payment.captured','payload':{'payment':{'entity':payment}}}
    assert send(event,'evt_1','bad').status_code==400
    assert not client.get('/api/billing/status',headers=h).json()['active']
    assert send(event,'evt_1').status_code==200
    before=client.get('/api/billing/status',headers=h).json()
    assert before['active'] and before['plan']=='premium'
    assert send(event,'evt_1').json()['duplicate']
    assert send(event,'evt_2').status_code==200
    assert client.get('/api/billing/status',headers=h).json()==before
    assert client.get('/api/billing/history',headers=other).json()==[]
    payment.update(status='refunded',amount_refunded=14900)
    assert send({'event':'refund.processed','payload':{'refund':{'entity':{'payment_id':'pay_Example'}}}},'evt_3').status_code==200
    assert not client.get('/api/billing/status',headers=h).json()['active']

def test_recurring_test_subscription_renewal_and_cancellation(client,monkeypatch):
    from app import recurring
    import hmac,hashlib,time
    h=reg(client,'subscriber@example.com');other=reg(client,'other@example.com')
    assert client.post('/api/billing/recurring',headers=h,json={'plan':'premium'}).status_code==503
    for key,value in {'RAZORPAY_KEY_ID':'rzp_test_fake','RAZORPAY_KEY_SECRET':'test-secret','RAZORPAY_WEBHOOK_SECRET':'webhook-secret','RAZORPAY_PREMIUM_PLAN_ID':'plan_Premium'}.items():monkeypatch.setenv(key,value)
    provider={'id':'sub_Example','plan_id':'plan_Premium','status':'active'}
    def fake(path,payload=None):
        if path.startswith('plans/'):return {'id':'plan_Premium','period':'monthly','interval':1,'item':{'currency':'INR','amount':14900}}
        if path=='subscriptions':return provider
        if path.endswith('/cancel'):provider['status']='cancelled'
        return provider
    monkeypatch.setattr(recurring,'request_provider',fake)
    monkeypatch.setattr(recurring,'fetch_payment',lambda pid:{'id':pid,'status':'captured','amount':14900,'currency':'INR'})
    r=client.post('/api/billing/recurring',headers=h,json={'plan':'premium'})
    assert r.status_code==200,r.text
    assert not client.get('/api/billing/status',headers=h).json()['active']
    assert client.post('/api/billing/recurring',headers=h,json={'plan':'premium'}).status_code==409
    assert client.post('/api/billing/order',headers=h,json={'plan':'premium'}).status_code==409
    assert client.post('/api/billing/recurring/sub_Example/cancel',headers=other).status_code==404
    def charge(pid,end,event_id):
        event={'event':'subscription.charged','payload':{'subscription':{'entity':{**provider,'current_end':end}},'payment':{'entity':{'id':pid}}}}
        raw=json.dumps(event).encode()
        return client.post('/api/billing/webhook',content=raw,headers={'X-Razorpay-Signature':hmac.new(b'webhook-secret',raw,hashlib.sha256).hexdigest(),'X-Razorpay-Event-Id':event_id})
    now=int(time.time())
    assert charge('pay_One',now+30*86400,'evt_sub1').status_code==200
    first=client.get('/api/billing/status',headers=h).json()
    assert first['active'] and first['plan']=='premium'
    assert charge('pay_One',now+30*86400,'evt_sub1').json()['duplicate']
    assert charge('pay_Two',now+60*86400,'evt_sub2').status_code==200
    renewed=client.get('/api/billing/status',headers=h).json()
    assert renewed['expires_at']>first['expires_at']
    assert charge('pay_old',now+15*86400,'evt_old').status_code==200
    assert client.get('/api/billing/status',headers=h).json()==renewed
    assert client.post('/api/billing/recurring/sub_Example/cancel',headers=h).json()['status']=='cancelled'
    assert client.get('/api/billing/status',headers=h).json()['active']
    monkeypatch.setenv('RAZORPAY_KEY_ID','rzp_live_blocked')
    assert client.post('/api/billing/recurring',headers=h,json={'plan':'premium'}).status_code==503

def test_health_security_headers_and_body_limit(client):
    health=client.get('/api/health')
    assert health.status_code==200 and health.json()['release']==app.version
    assert health.headers['x-content-type-options']=='nosniff'
    assert health.headers['cache-control']=='no-store'
    assert client.post('/api/auth/register',content=b'x'*8_000_001,headers={'content-type':'application/json'}).status_code==413

def test_reviewed_ai_provider_fallback_and_optional_email_gate(client,monkeypatch):
    import app.main as main
    from app.accounts import AccountVerification
    from datetime import datetime
    h=reg(client,'student@example.com');adm=reg(client,'admin@example.com')
    s=client.post('/api/admin/sources',headers=adm,json={'title':'Godavari geography','body':'Godavari is a river flowing through the state of Maharashtra.'}).json()
    client.patch(f"/api/admin/sources/{s['id']}/review",headers=adm)
    monkeypatch.setenv('ALLOW_BILLABLE_AI','true')
    monkeypatch.setenv('GEMINI_API_KEY','fake-test')
    monkeypatch.setenv('OPENAI_API_KEY','fake-test')
    providers=[]
    def answer(provider,model,key,question,context,language):
        providers.append(provider)
        return 'Unverified answer [999999]' if provider=='gemini' else f'गोदावरी नदी [{s["id"]}]'
    monkeypatch.setattr(main,'external_answer',answer)
    r=client.post('/api/tutor',headers=h,json={'question':'Godavari river','language':'mr'}).json()
    assert providers==['gemini','openai'] and r['mode']=='openai' and r['citations'][0]['id']==s['id']
    monkeypatch.setenv('REQUIRE_VERIFIED_EMAIL','true')
    assert client.get('/api/questions?demo=true',headers=h).status_code==403
    assert client.get('/api/account/status',headers=h).status_code==200
    with SessionLocal() as db:
        uid=db.query(User).filter_by(email='student@example.com').one().id
        db.add(AccountVerification(user_id=uid,verified_at=datetime.utcnow()));db.commit()
    assert client.get('/api/questions?demo=true',headers=h).status_code==200


def test_local_tutor_zero_external_calls_and_review_gates(client,monkeypatch):
    import app.main as main
    import app.rag as rag
    from app.main import Source
    monkeypatch.delenv('ALLOW_BILLABLE_AI',raising=False)
    monkeypatch.setenv('GEMINI_API_KEY','do-not-use')
    monkeypatch.setenv('OPENAI_API_KEY','do-not-use')
    monkeypatch.setenv('ENABLE_VECTOR_RAG','true')
    def unexpected(*args,**kwargs):raise AssertionError("external AI called")
    monkeypatch.setattr(main,'external_answer',unexpected)
    monkeypatch.setattr(rag,'embed',unexpected)
    h=reg(client,'student@example.com');adm=reg(client,'admin@example.com')
    with SessionLocal() as db:
        visible=Source(title='River geography',body='गोदावरी नदी महाराष्ट्रातून वाहते. Godavari is a river in Maharashtra.',reviewed=True,url='https://example.org/river')
        hidden=Source(title='Draft secret',body='Godavari private OCR draft: SHOULD NEVER LEAK.',reviewed=False)
        db.add_all([visible,hidden]);db.commit();vid=visible.id
    status=client.get('/api/tutor/status',headers=h).json()
    assert status['eligible_reviewed_documents']==1
    assert not status['external_generation_enabled'] and not status['external_embeddings_enabled']
    assert client.get('/api/tutor/status').status_code==401
    assert client.post('/api/admin/rag/index',headers=h).status_code==403
    assert client.post('/api/admin/rag/index?remote=true',headers=adm).status_code==503
    for question,language in [('Godavari river','en'),('गोदावरी नदी','mr')]:
        d=client.post('/api/tutor',headers=h,json={'question':question,'language':language}).json()
        assert d['mode']=='local_source_excerpt' and d['citations'][0]['id']==vid
        assert 'SHOULD NEVER LEAK' not in str(d)
    assert client.post('/api/tutor',headers=h,json={'question':'capital of Mars'}).json()['mode']=='no_verified_sources'
    # Cache warming cannot resurrect a source whose approval is revoked.
    assert client.post('/api/admin/rag/index',headers=adm).json()['indexed']==1
    with SessionLocal() as db:
        db.get(Source,vid).reviewed=False;db.commit()
    assert client.post('/api/tutor',headers=h,json={'question':'Godavari river'}).json()['mode']=='no_verified_sources'

def test_exact_question_answers_and_contradictions(client):
    h=reg(client,'student@example.com')
    with SessionLocal() as db:
        q=Question(subject='Math',exam='Group C',en='What is 5 + 3?',mr='५ + ३ किती?',options=json.dumps(['2','8','15','6']),correct=1,explanation_en='Reviewed answer key records 8.',explanation_mr='उत्तरतालिकेत ८ आहे.',source='Reviewed fixture key',reviewed=True)
        db.add(q);db.commit()
    answer=client.post('/api/tutor',headers=h,json={'question':'What is 5 + 3?'}).json()
    assert answer['mode']=='local_exact_question' and 'option 2: 8' in answer['answer']
    assert answer['citations'][0]['source_reference']=='Reviewed fixture key'
    answer=client.post('/api/tutor',headers=h,json={'question':'५ + ३ किती?','language':'mr'}).json()
    assert answer['mode']=='local_exact_question' and 'पर्याय 2: 8' in answer['answer']
    different=client.post('/api/tutor',headers=h,json={'question':'What is 5 - 3?'}).json()
    assert different['mode']!='local_exact_question'
    with SessionLocal() as db:
        db.add(Question(subject=q.subject,exam=q.exam,en=q.en,mr=q.mr,options=q.options,correct=0,explanation_en='Conflicting fixture',explanation_mr='विरोधी उत्तर',source='Conflicting fixture key',reviewed=True));db.commit()
    assert client.post('/api/tutor',headers=h,json={'question':'What is 5 + 3?'}).json()['mode']=='conflicting_sources'

def test_local_hybrid_relevance_and_bilingual_aliases():
    from app.local_rag import rank,words,vector,cosine
    from types import SimpleNamespace
    d=SimpleNamespace(id=1,title='Godavari',body='The Godavari river flows through Maharashtra.')
    unrelated=SimpleNamespace(id=2,title='Plants',body='Plants use sunlight and water to make food.')
    assert words('महाराष्ट्राची नदी')==['महाराष्ट्राची','नदी']
    assert rank('गोदावरी नदी',[unrelated,d])[0].doc.id==1
    assert rank('Godavri river',[unrelated,d])[0].doc.id==1
    assert rank('quantum Mars capital',[unrelated,d])==[]
    assert cosine(vector(['godavari']),vector(['godavari']))>0.999

def test_local_calculation_tutor_without_sources(client,monkeypatch):
    h=reg(client,'calc-student@example.test')
    monkeypatch.setenv('GEMINI_API_KEY','test-not-real')
    monkeypatch.setenv('OPENAI_API_KEY','test-not-real')
    monkeypatch.setenv('ALLOW_BILLABLE_AI','false')
    def forbidden(*args,**kwargs):raise AssertionError('Remote API must never be called')
    monkeypatch.setattr('app.main.external_answer',forbidden)
    en=client.post('/api/tutor',headers=h,json={'question':'What is 20% of 500?'}).json()
    assert en['mode']=='local_calculated' and '100' in en['answer'] and not en['citations']
    mr=client.post('/api/tutor',headers=h,json={'question':'५०० च्या २० टक्के किती?','language':'mr'}).json()
    assert mr['mode']=='local_calculated' and '100' in mr['answer'] and 'पडताळणी नाही' in mr['answer']
    assert client.post('/api/tutor',headers=h,json={'question':'What is the capital of Mars?'}).json()['mode']=='no_verified_sources'

# Synthetic test records only. Actual PYQ transcriptions remain private.
def synthetic_bank_packet(year='2025',number=1,diagram=False,mirror=False):
    from app.pyq_packet import packet_digest,DIRECT,MIRROR,hash_bytes
    import base64,struct,zlib
    p={'year':year,'number':number,'booklet':'A','exam':'Group B/C' if year=='2023' else 'Group C','subject':'Geography','page':3,
       'en':f'Synthetic review test question {number}','mr':f'केवळ चाचणीसाठी प्रश्न {number}',
       'options_en':['one','two','three','four'],'options_mr':['एक','दोन','तीन','चार'],
       'options':['one / एक','two / दोन','three / तीन','four / चार'],'correct':1,
       'paper':f'private/{year} synthetic test paper.pdf','paper_sha':'a'*64,'key':f'private/{year} synthetic test key.pdf','key_sha':'b'*64,
       'key_page':1,'key_entry':f'{number} 2 1 3 4','evidence_status':MIRROR if mirror else DIRECT,
       'evidence_url':'https://example.test/synthetic-key.pdf' if mirror else 'https://mpsc.gov.in/answer_keys_of_examinations/45','diagram':None}
    if diagram:
        def chunk(t,b):return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b)&0xffffffff)
        data=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b'\x00\xff\xff\xff'))+chunk(b'IEND',b'')
        p['diagram']={'sha256':hash_bytes(data),'alt_en':'Synthetic figure only','alt_mr':'केवळ चाचणी आकृती','png_b64':base64.b64encode(data).decode('ascii')}
    p['digest']=packet_digest(p);return p

def bank_catalog_payload(packets):
    from app.pyq_packet import item_key,CATALOG_VERSION
    return {'version':CATALOG_VERSION,'items':{item_key(p):[p['digest'],p['evidence_status'],'image' if p['diagram'] else 'text'] for p in packets}}

def bank_approval(p,**updates):
    return {'digest':p['digest'],'checked_paper':True,'checked_options_and_text':True,'checked_final_key':True,'checked_content_rights':True,'checked_diagram':True,**updates}

def test_source_bound_review_bank_e2e(client,monkeypatch):
    from app.pyq_packet import CATALOG_VERSION,packet_digest,item_key
    from copy import deepcopy
    adm=reg(client,'admin@example.com');student=reg(client,'bankstudent@example.com')
    text=synthetic_bank_packet(number=1);fig=synthetic_bank_packet(number=2,diagram=True);mirror=synthetic_bank_packet(year='2019',number=3,mirror=True)
    packets=[text,fig,mirror]
    catalog=bank_catalog_payload(packets)
    assert client.post('/api/admin/review-bank/catalog',json=catalog,headers=student).status_code==403
    assert client.post('/api/admin/review-bank/stage',json={'catalog_version':CATALOG_VERSION,'records':packets},headers=adm).status_code==422
    resp=client.post('/api/admin/review-bank/catalog',json=catalog,headers=adm)
    assert resp.status_code==200,resp.text
    assert client.post('/api/admin/review-bank/catalog',json=catalog,headers=adm).json()['already_installed']
    assert client.post('/api/admin/review-bank/catalog',json=bank_catalog_payload([text]),headers=adm).status_code==409
    payload={'catalog_version':CATALOG_VERSION,'records':packets}
    assert client.post('/api/admin/review-bank/stage',json=payload,headers=student).status_code==403
    assert client.get('/api/admin/review-bank',headers=student).status_code==403
    bad=deepcopy(text);bad['en']='Tampered synthetic question';bad['digest']=packet_digest(bad)
    assert client.post('/api/admin/review-bank/stage',json={'catalog_version':CATALOG_VERSION,'records':[fig,bad]},headers=adm).status_code==422
    assert client.get('/api/admin/review-bank',headers=adm).json()['total']==0
    staged=client.post('/api/admin/review-bank/stage',json=payload,headers=adm)
    assert staged.status_code==200,staged.text
    assert staged.json()=={'inserted':3,'already_staged':0,'published':0}
    priority=client.get('/api/admin/review-bank?priority=true',headers=adm).json()
    assert priority['total']==1 and priority['rows'][0]['item_key']==item_key(text)
    assert client.get('/api/admin/launch-readiness',headers=adm).json()['priority_direct_text_pending']==1
    assert client.post('/api/admin/review-bank/stage',json=payload,headers=adm).json()['already_staged']==3
    assert client.get('/api/questions?year=2025',headers=student).json()['questions']==[]
    assert client.get('/api/admin/launch-readiness',headers=student).status_code==403
    detail=client.get('/api/admin/review-bank/'+item_key(fig),headers=adm).json()
    assert detail['question']['diagram']['data_uri'].startswith('data:image/png;base64,')
    assert detail['status']=='pending'
    assert client.patch('/api/admin/questions/'+str(detail['question_id'])+'/review',headers=adm).status_code==422
    route='/api/admin/review-bank/'+item_key(fig)+'/approve'
    assert client.post(route,json=bank_approval(fig,checked_diagram=False),headers=adm).status_code==422
    assert client.post(route,json=bank_approval(fig),headers=student).status_code==403
    assert client.post('/api/admin/review-bank/'+item_key(mirror)+'/approve',json=bank_approval(mirror),headers=adm).status_code==422
    assert client.post('/api/admin/review-bank/'+item_key(mirror)+'/approve',json=bank_approval(mirror,official_key_reference='https://mpsc.gov.in.evil.test/key'),headers=adm).status_code==422
    for p in (text,fig):
        r=client.post('/api/admin/review-bank/'+item_key(p)+'/approve',json=bank_approval(p),headers=adm)
        assert r.status_code==200,r.text
        assert r.json()['reviewed'] is True
    qs=client.get('/api/questions?year=2025&exam=Group%20C',headers=student).json()['questions']
    assert len(qs)==2 and all('correct' not in q for q in qs)
    photo=next(q for q in qs if 'diagram' in q)
    assert photo['id']==detail['question_id']
    assert client.get('/api/questions?year=2019',headers=student).json()['questions']==[]
    m=client.post('/api/mocks',json={'year':'2025','exam':'Group C','count':2},headers=student)
    assert m.status_code==200,m.text
    assert any(q.get('diagram') for q in m.json()['questions']) and all('correct' not in q for q in m.json()['questions'])
    # Diagram questions are deliberately excluded from the text-only tutor.
    a=client.post('/api/tutor',json={'question':text['en']},headers=student).json()
    assert a['mode']=='local_exact_question'
    d=client.post('/api/tutor',json={'question':fig['en']},headers=student).json()
    assert d['mode']!='local_exact_question'
    assert client.patch('/api/admin/questions/'+str(photo['id'])+'/unpublish',headers=adm).status_code==200
    assert all(q['id']!=photo['id'] for q in client.get('/api/questions?year=2025',headers=student).json()['questions'])
    readiness=client.get('/api/admin/launch-readiness',headers=adm).json()
    assert readiness['published_source_bound']==1 and readiness['pending_owner_review']==2 and readiness['commercial_launch_approved'] is False

def test_learning_entitlements_are_enforced(client):
    from app.main import Subscription
    from datetime import datetime,timedelta
    h=reg(client,'planstudent@example.com')
    me=client.get('/api/me',headers=h).json();assert me['learning_limits']['practice_questions']==20
    assert client.get('/api/questions?demo=true&limit=100',headers=h).status_code==403
    assert client.post('/api/mocks',json={'demo':True,'count':100},headers=h).status_code==403
    for _ in range(2):
        assert client.post('/api/mocks',json={'demo':True,'count':2},headers=h).status_code==200
    assert client.post('/api/mocks',json={'demo':True,'count':2},headers=h).status_code==429
    with SessionLocal() as db:
        sub=db.query(Subscription).filter_by(user_id=me['id']).one()
        sub.plan='premium';sub.status='active';sub.expires_at=datetime.utcnow()+timedelta(days=1);db.commit()
    assert client.get('/api/me',headers=h).json()['learning_limits']['practice_questions']==60
    assert client.get('/api/questions?demo=true&limit=60',headers=h).status_code==200
    assert client.post('/api/mocks',json={'demo':True,'count':2},headers=h).status_code==200
    with SessionLocal() as db:
        sub=db.query(Subscription).filter_by(user_id=me['id']).one();sub.status='refunded';db.commit()
    assert client.get('/api/me',headers=h).json()['plan']=='free'
    assert client.get('/api/questions?demo=true&limit=60',headers=h).status_code==403

def test_persistent_rate_limits_and_validation_redaction(client):
    from app.rate_limit import allow,RequestWindow
    from concurrent.futures import ThreadPoolExecutor
    # Direct atomic counter across independent DB sessions.
    with ThreadPoolExecutor(max_workers=8) as pool:
        hits=list(pool.map(lambda _:allow('synthetic-concurrency','synthetic-identity',5,now=1800000000),range(25)))
    assert sum(hits)==5
    assert not allow('synthetic-concurrency','synthetic-identity',5,now=1800000000)
    assert allow('synthetic-concurrency','synthetic-identity',5,now=1800000060)
    with SessionLocal() as db:assert all('synthetic' not in x.bucket for x in db.query(RequestWindow).all())
    r=client.post('/api/auth/register',json={'email':'e@example.test','name':'AA','password':'shortpw'})
    assert r.status_code==422 and 'shortpw' not in r.text
    for _ in range(8):assert client.post('/api/auth/login',json={'email':'doesnotexist@example.test','password':'wrong-password'}).status_code==401
    assert client.post('/api/auth/login',json={'email':'doesnotexist@example.test','password':'wrong-password'}).status_code==429
    assert client.post('/api/auth/register',content=b'x'*8_000_001).headers['x-content-type-options']=='nosniff'

def test_structured_ocr_candidate_owner_gate(client):
    h=reg(client,'reviewstudent@example.test');adm=reg(client,'admin@example.com')
    candidate={'source':'Synthetic Talathi 2023 paper','page':3,'number':1,'question':'Synthetic question for testing only','options':['one','two','three','four'],
      'evidence':{'paper_sha256':'a'*64,'record_key':'2023:111222333','year':'2023','exam':'Talathi','key_status':'official_change_notice_no_option','flags':['test_only'],'question_id':'111222333'}}
    r=client.post('/api/admin/import/candidates',headers=adm,json={'candidates':[candidate]})
    assert r.status_code==200,r.text
    assert client.post('/api/admin/import/candidates',headers=adm,json={'candidates':[candidate]}).json()['inserted']==0
    changed={**candidate,'question':'Changed synthetic question'}
    assert client.post('/api/admin/import/candidates',headers=adm,json={'candidates':[changed]}).status_code==409
    cid=client.get('/api/admin/import/candidates',headers=adm).json()['candidates'][0]['id']
    q={'subject':'History','exam':'Talathi','en':'Synthetic test review question','mr':'केवळ चाचणी प्रश्न आहे','options':['one','two','three','four'],'correct':1,'explanation_en':'Synthetic answer','explanation_mr':'चाचणी उत्तर','source':'Synthetic paper only'}
    r=client.post(f'/api/admin/import/candidates/{cid}/convert',headers=adm,json=q);assert r.status_code==200,r.text
    qid=r.json()['id']
    assert client.patch(f'/api/admin/questions/{qid}/review',headers=adm).status_code==422
    assert not client.get('/api/questions?exam=Talathi&year=2023',headers=h).json()['questions']
    approval={'checked_paper':True,'checked_bilingual_text':True,'checked_final_key':True,'checked_rights':True,'official_key_url':'https://mahabhumi.gov.in/synthetic-test-key.pdf','key_reference':'Synthetic test page 3 option B','correct':1}
    assert client.post(f'/api/admin/questions/{qid}/approve-candidate',headers=h,json=approval).status_code==403
    assert client.post(f'/api/admin/questions/{qid}/approve-candidate',headers=adm,json={**approval,'official_key_url':'https://mahabhumi.gov.in.evil.test/key'}).status_code==422
    assert client.post(f'/api/admin/questions/{qid}/approve-candidate',headers=adm,json={**approval,'correct':2}).status_code==422
    assert client.post(f'/api/admin/questions/{qid}/approve-candidate',headers=adm,json={**approval,'checked_final_key':False}).status_code==422
    assert client.post(f'/api/admin/questions/{qid}/approve-candidate',headers=adm,json=approval).status_code==200
    assert client.get('/api/questions?exam=Talathi&year=2023',headers=h).json()['questions'][0]['id']==qid
    assert client.get('/api/admin/operations',headers=h).status_code==403
    assert client.get('/api/admin/operations',headers=adm).json()['schema']['ok']

def test_account_export_and_closure_isolated(client):
    from app.privacy import ClosedAccount
    from app.main import Attempt,Subscription,PlanTask
    h=reg(client,'closure@example.test');other=reg(client,'otherprivacy@example.test')
    q=client.get('/api/questions?demo=true',headers=h).json()['questions'][0]
    assert client.post('/api/attempts',headers=h,json={'question_id':q['id'],'selected':1}).status_code==200
    assert client.post('/api/plan/generate',headers=h,json={'hours':2}).status_code==200
    m=client.post('/api/mocks',headers=h,json={'demo':True,'count':2}).json()
    assert client.post(f"/api/mocks/{m['id']}/answer",headers=h,json={'question_id':m['questions'][0]['id'],'selected':1}).status_code==200
    pw={'password':'GoodPassword1234'}
    result=client.post('/api/account/export',headers=h,json=pw)
    assert result.status_code==200,result.text
    data=result.json()
    assert data['profile']['email']=='closure@example.test' and len(data['attempts']['items'])==1 and len(data['mock_answers']['items'])==1
    assert 'GoodPassword1234' not in result.text and 'pw_hash' not in result.text
    assert client.post('/api/account/export',headers=other,json=pw).json()['attempts']['items']==[]
    assert client.post('/api/account/close',headers=h,json={**pw,'confirmation':'wrong'}).status_code==422
    uid=client.get('/api/me',headers=h).json()['id']
    r=client.post('/api/account/close',headers=h,json={**pw,'confirmation':'CLOSE'})
    assert r.status_code==200,r.text
    assert client.get('/api/me',headers=h).status_code==401
    assert client.get('/api/me',headers=other).status_code==200
    with SessionLocal() as db:
        assert db.get(ClosedAccount,uid)
        assert db.get(User,uid).email.endswith('@invalid.example')
        assert not db.query(Attempt).filter_by(user_id=uid).count()
        assert not db.query(PlanTask).filter_by(user_id=uid).count()
        assert db.query(Subscription).filter_by(user_id=uid).one().status=='closed'

def test_practice_generation_review_gate_and_mock_selection(client):
    h=reg(client,'student@example.com');a=reg(client,'admin@example.com')
    endpoint='/api/admin/intelligence/generate'
    assert client.post(endpoint,headers=h,json={'count':3}).status_code==403
    r=client.post(endpoint,headers=a,json={'count':8,'topic':'percentage','exam':'Group B'})
    assert r.status_code==200,r.text
    d=r.json();assert d['created']==8 and not d['reviewed'] and not d['official_pyq']
    qid=d['ids'][0]
    assert client.get('/api/questions?origin=generated',headers=h).json()['questions']==[]
    assert client.post('/api/attempts',headers=h,json={'question_id':qid,'selected':0}).status_code==404
    assert client.patch(f'/api/admin/questions/{qid}/review',headers=a).status_code==422
    url=f'/api/admin/intelligence/drafts/{qid}/approve'
    assert client.post(url,headers=h,json={'checked_bilingual':True,'checked_solution':True,'confirmed_not_official':True}).status_code==403
    assert client.post(url,headers=a,json={'checked_bilingual':True,'checked_solution':False,'confirmed_not_official':True}).status_code==422
    assert client.post(url,headers=a,json={'checked_bilingual':True,'checked_solution':True,'confirmed_not_official':True}).status_code==200
    assert client.get('/api/questions',headers=h).json()['questions']==[]
    result=client.get('/api/questions?origin=generated',headers=h).json()['questions']
    assert len(result)==1 and result[0]['origin']=='generated_practice' and 'correct' not in result[0]
    assert client.get('/api/intelligence/patterns',headers=h).json()['verified_evidence_records']==0
    assert client.get('/api/questions?origin=generated&year=2026',headers=h).status_code==422
    for strategy in ('pattern','adaptive'):
        r=client.post('/api/mocks',headers=h,json={'count':1,'origin':'generated','strategy':strategy})
        assert r.status_code==200,r.text
        assert r.json()['questions'][0]['id']==qid and 'correct' not in r.json()['questions'][0]
    assert client.get('/api/admin/intelligence',headers=h).status_code==403

def test_live_retrieval_fallback_is_bounded_and_cited(client,monkeypatch):
    from app import live_knowledge as live
    from app import main
    live._cache.clear()
    seen=[]
    def fake(site):
        seen.append(site.url)
        assert live.allowed(site.url)
        return 'Maharashtra is a state. Administratively, the state is divided into six revenue divisions comprising 36 districts. The Konkan region receives heavy rainfall.'
    monkeypatch.setattr(live,'fetch',fake)
    monkeypatch.setattr(main,'external_answer',lambda *_:pytest.fail('Paid AI called'))
    monkeypatch.delenv('ALLOW_BILLABLE_AI',raising=False)
    h=reg(client,'student@example.com')
    for _ in range(2):
        d=client.post('/api/tutor',headers=h,json={'question':'Maharashtra districts','live_lookup':True}).json()
        assert d['mode']=='live_official_fact',d
        assert d['citations'][0]['url']==live.SITES[0].url and '36' in d['answer']
    assert len(seen)==1
    assert not live.allowed('https://sdma.maharashtra.gov.in.evil.example/en/maharashtra/')
    assert not live.allowed('https://sdma.maharashtra.gov.in/en/maharashtra/?query=student')
    d=client.post('/api/tutor',headers=h,json={'question':'capital of Mars','live_lookup':True}).json()
    assert d['mode']=='no_verified_sources' and len(seen)==1
    live._cache.clear()
    def bad(site):raise ValueError('unavailable')
    monkeypatch.setattr(live,'fetch',bad)
    d=client.post('/api/tutor',headers=h,json={'question':'Maharashtra districts','live_lookup':True}).json()
    assert d['mode']=='no_verified_sources'
    live._cache.clear()

def test_auto_generation_idempotent_and_bilingual_geography(client,monkeypatch):
    from app import intelligence as intel
    from app import live_knowledge as live
    a=reg(client,'admin@example.com')
    with SessionLocal() as db:
        owner=db.query(User).filter_by(email='admin@example.com').one()
        assert intel.generate_batch(db,owner.id,intel.GenerateInput(count=3),system=True)['created']==3
        assert intel.generate_batch(db,owner.id,intel.GenerateInput(count=3),system=True)['created']==0
    live._cache.clear()
    monkeypatch.setattr(live,'fetch',lambda s:'Maharashtra has a 720-kilometer-long coastline and 36 districts.' if s.language=='en' else 'महाराष्ट्राला 720 किमी लांबीचा समुद्रकिनारा लाभला आहे. राज्याची 36 जिल्ह्यांमध्ये विभागणी केली आहे.')
    res=client.post('/api/admin/intelligence/generate-geography',headers=a)
    assert res.status_code==200,res.text
    assert res.json()['created']==2 and not res.json()['reviewed']
    assert client.post('/api/admin/intelligence/generate-geography',headers=a).json()['created']==0
    live._cache.clear()

def test_live_current_affairs_timestamped_feed(client):
    from datetime import datetime,timedelta
    from app.official_feeds import OfficialItem,FeedState
    h=reg(client,'student@example.com')
    now=datetime.utcnow()
    with SessionLocal() as db:
        db.add(FeedState(feed='pib',checked=now,success=now,error=None))
        db.add(OfficialItem(id='a'*64,feed='pib',title='Synthetic CI official headline fixture',url='https://pib.gov.in/PressReleasePage.aspx?PRID=1',published=now-timedelta(hours=1)))
        db.commit()
    d=client.post('/api/tutor',headers=h,json={'question':'latest current affairs','live_lookup':True}).json()
    assert d['mode']=='official_headlines' and d['citations'][0]['url'].startswith('https://pib.gov.in/')
    with SessionLocal() as db:
        db.get(FeedState,'pib').success=now-timedelta(days=2);db.commit()
    d=client.post('/api/tutor',headers=h,json={'question':'latest current affairs','live_lookup':True}).json()
    assert d['mode']=='cached_official_headlines' and 'freshness is not guaranteed' in d['answer']

def test_existing_ocr_evidence_backfill_preparation_and_approval(client):
    import hashlib,copy
    h=reg(client,'student@example.com');adm=reg(client,'admin@example.com')
    paper='a'*64;key='b'*64
    ref=lambda n:hashlib.sha256((paper+':A:'+str(n)).encode()).hexdigest()
    source='Synthetic paper used solely in isolated tests'
    raw='Synthetic OCR evidence fixture'
    candidates=[{'source':source,'page':3,'number':n,'reference_id':ref(n),'raw_bilingual_question':raw,'suggested_answer_index':1} for n in (1,2,3)]
    assert client.post('/api/admin/import/candidates',headers=adm,json={'candidates':candidates}).json()['inserted']==3
    rows=client.get('/api/admin/import/candidates',headers=adm).json()['candidates']
    cid=next(x['id'] for x in rows if x['number']==3)
    draft={'subject':'Aptitude','exam':'Group B','en':'Synthetic test question only?', 'mr':'केवळ चाचणीसाठी प्रश्न?', 'options':['One','Two','Three','Four'],'correct':1,'explanation_en':'Test explanation only.','explanation_mr':'केवळ चाचणी स्पष्टीकरण.','source':'Synthetic evidence fixture'}
    qid=client.post(f'/api/admin/import/candidates/{cid}/convert',headers=adm,json=draft).json()['id']
    assert client.patch(f'/api/admin/questions/{qid}/review',headers=adm).status_code==422
    def ev(n):
        return {'reference_id':ref(n),'source':source,'page':3,'number':n,'text_sha256':hashlib.sha256(raw.encode()).hexdigest(),'evidence':{'paper_sha256':paper,'record_key':'A:'+str(n),'exam':'Group B','year':'2026','key_status':'publisher_pair_byte_match_ocr_pending','flags':['test_only'],'booklet':'A','number':n,'paper_url':'https://mpsc.gov.in/test-paper','key_url':'https://mpsc.gov.in/test-key','key_sha256':key,'key_page':1,'key_option_one_based':2}}
    path='/api/admin/content-quality'
    assert client.get(path,headers=h).status_code==403
    assert client.post(path+'/attach-evidence',headers=h,json={'records':[ev(1)]}).status_code==403
    bad=ev(2);bad['text_sha256']='c'*64
    assert client.post(path+'/attach-evidence',headers=adm,json={'records':[ev(1),bad]}).status_code==409
    assert client.get(path,headers=adm).json()['evidence_status']=={'missing_structured_evidence':3}
    batch={'records':[ev(1),ev(2),ev(3)]}
    res=client.post(path+'/attach-evidence',headers=adm,json=batch)
    assert res.status_code==200,res.text
    assert res.json()=={'attached':3,'unchanged':0,'published':0}
    assert client.post(path+'/attach-evidence',headers=adm,json=batch).json()['unchanged']==3
    conflicting=ev(1);conflicting['evidence']['key_url']='https://mpsc.gov.in/other-key'
    assert client.post(path+'/attach-evidence',headers=adm,json={'records':[conflicting]}).status_code==409
    assert client.post('/api/admin/import/candidates',headers=adm,json={'candidates':candidates}).json()['inserted']==0
    row=ev(1);row.pop('evidence');row.update(question=draft,checked_visual_source=True,checked_key_row=True)
    invalid=copy.deepcopy(row);invalid['checked_visual_source']=False
    assert client.post(path+'/prepare',headers=adm,json={'records':[invalid]}).status_code==422
    invalid=copy.deepcopy(row);invalid['question']['correct']=0
    assert client.post(path+'/prepare',headers=adm,json={'records':[invalid]}).status_code==422
    prepared=client.post(path+'/prepare',headers=adm,json={'records':[row]})
    assert prepared.status_code==200,prepared.text
    assert prepared.json()['prepared']==1 and prepared.json()['published']==0
    qid=prepared.json()['question_ids'][0]
    assert client.post(path+'/prepare',headers=adm,json={'records':[row]}).json()['already']==1
    assert client.get('/api/questions?year=2026&subject=Mathematics',headers=h).json()['questions']==[]
    assert client.patch(f'/api/admin/questions/{qid}/review',headers=adm).status_code==422
    approve={'checked_paper':True,'checked_bilingual_text':True,'checked_final_key':True,'checked_rights':True,'official_key_url':'https://mpsc.gov.in/other-key','key_reference':'Set A Q1, final key page 1, option 2','correct':1}
    assert client.post(f'/api/admin/questions/{qid}/approve-candidate',headers=adm,json=approve).status_code==422
    approve['official_key_url']='https://mpsc.gov.in/test-key'
    assert client.post(f'/api/admin/questions/{qid}/approve-candidate',headers=adm,json=approve).status_code==200
    assert client.get('/api/questions?year=2026&subject=Mathematics',headers=h).json()['questions'][0]['id']==qid
    for year in ('2017','2020','2026'):
        assert client.get('/api/questions?year='+year,headers=h).status_code==200
    assert client.get('/api/questions?year=1900',headers=h).status_code==422

def test_legacy_fingerprint_backfill_preserves_existing_publication(client):
    import hashlib
    from app.features import Candidate
    adm=reg(client,'admin@example.com')
    items=[{'source':'Synthetic legacy PDF test fixture','page':i,'number':i,'question':'Synthetic legacy text '+str(i),'suggested_answer_index':1} for i in (1,2)]
    assert client.post('/api/admin/import/candidates',headers=adm,json={'candidates':items}).json()['inserted']==2
    with SessionLocal() as db:
        rows=db.query(Candidate).order_by(Candidate.id).all()
        # Simulate a preexisting published record, not a new production approval.
        q=Question(subject='Aptitude',exam='Talathi',en='Legacy synthetic fixture',mr='जुना नमुना प्रश्न',options=json.dumps(['A','B','C','D']),correct=1,explanation_en='Test',explanation_mr='चाचणी',source='Synthetic legacy PDF',reviewed=True)
        db.add(q);db.flush();rows[1].status='converted';rows[1].question_id=q.id
        manifest=[{'candidate_fingerprint':r.fingerprint,'source':r.source,'page':r.page,'number':json.loads(r.payload)['number'],'text_sha256':hashlib.sha256(json.loads(r.payload)['question'].encode()).hexdigest(),'evidence':{'paper_sha256':'a'*64,'record_key':'legacy:'+r.fingerprint[:48],'exam':'Talathi','year':'2023','key_status':'printed_compilation_only','flags':['legacy_ocr_unverified','duplicate_text_review']}} for r in rows]
        db.commit()
    path='/api/admin/content-quality/attach-evidence'
    assert client.post(path,headers=adm,json={'records':manifest}).status_code==409
    res=client.post(path,headers=adm,json={'records':manifest,'skip_published':True})
    assert res.status_code==200,res.text
    assert res.json()=={'attached':1,'unchanged':0,'skipped_published':1,'published':0}
    again=client.post(path,headers=adm,json={'records':manifest,'skip_published':True}).json()
    assert again['unchanged']==1 and again['skipped_published']==1
    summary=client.get('/api/admin/content-quality',headers=adm).json()
    assert summary['evidence_flags']['duplicate_text_review']==1
    assert summary['evidence_status']=={'printed_compilation_only':1,'missing_structured_evidence':1}
    assert client.get('/api/questions?exam=Talathi',headers=adm).json()['questions'][0]['id']==q.id

def test_live_checkout_gate_and_test_entitlement_isolation(client,monkeypatch):
    from app import live_billing
    from app.main import Subscription
    from datetime import datetime,timedelta
    h=reg(client,'live-gate@example.com');adm=reg(client,'admin@example.com')
    monkeypatch.setenv('SPARDHAAI_PAYMENT_MODE','live')
    monkeypatch.setenv('RAZORPAY_LIVE_KEY_ID','rzp_live_SyntheticTestOnly')
    monkeypatch.setenv('RAZORPAY_LIVE_KEY_SECRET','synthetic-secret')
    monkeypatch.setenv('RAZORPAY_LIVE_WEBHOOK_SECRET','synthetic-webhook')
    monkeypatch.setenv('RAZORPAY_KEY_ID','rzp_test_SyntheticTestOnly')
    monkeypatch.setenv('RAZORPAY_KEY_SECRET','test-secret')
    monkeypatch.setattr(live_billing,'provider',lambda *a,**k: (_ for _ in ()).throw(AssertionError('Never contact provider when blocked')))
    with SessionLocal() as db:
        uid=db.query(User).filter_by(email='live-gate@example.com').one().id
        s=db.query(Subscription).filter_by(user_id=uid).one()
        s.plan='pro';s.status='active';s.expires_at=datetime.utcnow()+timedelta(days=30);db.commit()
    assert client.get('/api/billing/status',headers=h).json()['plan']=='free'
    assert client.get('/api/me',headers=h).json()['plan']=='free'
    request={'plan':'premium','accepted_terms':True,'policy_version':live_billing.POLICY_VERSION}
    assert client.post('/api/billing/live/order',headers=h,json=request).status_code==503
    assert client.post('/api/billing/order',headers=h,json={'plan':'premium'}).status_code==403
    assert client.post('/api/billing/recurring',headers=h,json={'plan':'premium'}).status_code==403
    assert client.get('/api/admin/billing/readiness',headers=h).status_code==403
    readiness=client.get('/api/admin/billing/readiness',headers=adm).json()
    assert not readiness['ready'] and not readiness['checks']['checkout_switch']
    assert 'synthetic-secret' not in json.dumps(readiness)
    assert client.get('/policies').status_code==200 and 'Draft for owner review' in client.get('/policies').text

def test_live_capture_reconcile_refund_and_mode_separation(client,monkeypatch):
    import hmac,hashlib
    from datetime import datetime,timedelta
    from app import live_billing
    from app.accounts import AccountVerification
    from app.main import Subscription
    h=reg(client,'livebuyer@example.com');other=reg(client,'otherbuyer@example.com');adm=reg(client,'admin@example.com')
    monkeypatch.setenv('SPARDHAAI_PAYMENT_MODE','live')
    # Synthetic credentials and mocked provider exclusively; no real network call.
    monkeypatch.setenv('RAZORPAY_LIVE_KEY_ID','rzp_live_SyntheticTestOnly')
    monkeypatch.setenv('RAZORPAY_LIVE_KEY_SECRET','synthetic-secret')
    monkeypatch.setenv('RAZORPAY_LIVE_WEBHOOK_SECRET','synthetic-webhook')
    monkeypatch.setenv('ENABLE_LEGACY_LIVE_PREPAID','true')  # Preserve coverage of the retired compatibility API.
    monkeypatch.setattr(live_billing,'gates',lambda db:{'ready':True,'checks':{},'mode':'live','reviewed_questions':100,'minimum_reviewed_questions':100})
    payments={};orders={};calls=[]
    def provider(path,payload=None):
        calls.append(path)
        if path=='orders':
            oid='order_LiveExample'+str(len(orders)+1)
            orders[oid]={'id':oid,**payload}
            return orders[oid]
        if path.startswith('orders/') and path.endswith('/payments'):
            oid=path.split('/')[1];return {'items':[p for p in payments.values() if p['order_id']==oid]}
        return dict(payments[path.split('/')[-1]])
    monkeypatch.setattr(live_billing,'provider',provider)
    purchase={'plan':'premium','accepted_terms':True,'policy_version':live_billing.POLICY_VERSION}
    assert client.post('/api/billing/live/order',headers=h,json=purchase).status_code==403
    with SessionLocal() as db:
        uid=db.query(User).filter_by(email='livebuyer@example.com').one().id
        db.add(AccountVerification(user_id=uid,verified_at=datetime.utcnow()));db.commit()
    assert client.post('/api/billing/live/order',headers=h,json={**purchase,'accepted_terms':False}).status_code==422
    assert client.post('/api/billing/live/order',headers=h,json={**purchase,'policy_version':'old'}).status_code==422
    o=client.post('/api/billing/live/order',headers=h,json=purchase)
    assert o.status_code==200,o.text
    oid=o.json()['order_id'];assert o.json()['amount']==14900 and o.json()['mode']=='live'
    assert client.post('/api/billing/live/order',headers=h,json=purchase).json()['order_id']==oid
    assert calls.count('orders')==1
    assert client.post('/api/billing/live/order',headers=h,json={**purchase,'plan':'pro'}).status_code==409
    assert client.get('/api/billing/status',headers=h).json()['active'] is False
    pid='pay_LiveExample1';payments[pid]={'id':pid,'order_id':oid,'amount':14900,'currency':'INR','status':'authorized','amount_refunded':0}
    sig=hmac.new(b'synthetic-secret',(oid+'|'+pid).encode(),hashlib.sha256).hexdigest()
    verify={'order_id':oid,'payment_id':pid,'signature':sig}
    assert client.post('/api/billing/live/verify',headers=other,json=verify).status_code==404
    assert client.post('/api/billing/live/verify',headers=h,json={**verify,'signature':'0'*64}).status_code==400
    assert client.post('/api/billing/live/verify',headers=h,json=verify).status_code==409
    payments[pid]['status']='captured';payments[pid]['amount']=29900
    assert client.post('/api/billing/live/verify',headers=h,json=verify).status_code==409
    payments[pid]['amount']=14900
    def hook(eid,kind,pid,secret=b'synthetic-webhook'):
        entity={'id':pid} if kind=='payment.captured' else {'payment_id':pid,'id':'rfnd_Synthetic','amount':payments[pid]['amount_refunded'],'status':'processed'}
        raw=json.dumps({'event':kind,'payload':{'payment' if kind=='payment.captured' else 'refund':{'entity':entity}}}).encode()
        return client.post('/api/billing/live/webhook',content=raw,headers={'X-Razorpay-Signature':hmac.new(secret,raw,hashlib.sha256).hexdigest(),'X-Razorpay-Event-Id':eid})
    assert hook('evt_bad','payment.captured',pid,b'wrong').status_code==400
    assert hook('evt_one','payment.captured',pid).status_code==200
    first=client.post('/api/billing/live/verify',headers=h,json=verify).json()
    assert first['state']=='paid' and first['mode']=='live'
    assert hook('evt_one','payment.captured',pid).json()['duplicate']
    assert client.post('/api/billing/live/verify',headers=h,json=verify).json()==first
    assert client.get('/api/billing/status',headers=h).json()['plan']=='premium'
    assert client.get('/api/billing/history',headers=other).json()==[]
    o2=client.post('/api/billing/live/order',headers=h,json={**purchase,'plan':'pro'}).json()
    oid2=o2['order_id'];pid2='pay_LiveExample2'
    payments[pid2]={'id':pid2,'order_id':oid2,'amount':29900,'currency':'INR','status':'captured','amount_refunded':0}
    result=client.post('/api/billing/live/reconcile',headers=h,json={'order_id':oid2}).json()
    assert result['state']=='paid' and result['access_from']==first['expires_at']
    assert client.get('/api/billing/status',headers=h).json()['plan']=='premium'
    assert client.post('/api/billing/live/reconcile',headers=other,json={'order_id':oid2}).status_code==404
    # Pause new checkouts; reconciliation remains enabled.
    monkeypatch.setattr(live_billing,'gates',lambda db:{'ready':False,'checks':{}})
    assert client.post('/api/billing/live/order',headers=h,json=purchase).status_code==503
    payments[pid]['amount_refunded']=500
    assert hook('evt_partial','refund.processed',pid).status_code==200
    assert client.get('/api/billing/status',headers=h).json()['plan']=='premium'
    payments[pid]['amount_refunded']=14900;payments[pid]['status']='refunded'
    assert hook('evt_refund','refund.processed',pid).status_code==200
    # A replay cannot restore the refunded grant, and the separate queued Pro grant remains intact.
    payments[pid]['amount_refunded']=0;payments[pid]['status']='captured'
    assert hook('evt_old','payment.captured',pid).status_code==200
    history=client.get('/api/billing/history',headers=h).json()
    assert next(x for x in history if x['order_id']==oid)['state']=='refunded'
    assert next(x for x in history if x['order_id']==oid2)['state']=='paid'
    assert client.get('/api/billing/status',headers=h).json()['plan']=='free'
    assert client.get('/api/admin/billing/live-orders',headers=h).status_code==403
    assert len(client.get('/api/admin/billing/live-orders',headers=adm).json())==2
    # Exercise the mode rollback in a new rate-limit window; the prior scenario
    # deliberately exceeds a normal student's requests in a minute.
    from app.rate_limit import RequestWindow
    with SessionLocal() as db:
        db.query(RequestWindow).delete();db.commit()
    # Even accidental return to test mode must not grant legacy test access.
    with SessionLocal() as db:
        sub=db.query(Subscription).filter_by(user_id=uid).one()
        sub.plan='pro';sub.status='active';sub.expires_at=datetime.utcnow()+timedelta(days=30);db.commit()
    monkeypatch.setenv('SPARDHAAI_PAYMENT_MODE','test')
    assert client.get('/api/me',headers=h).json()['plan']=='free'
    assert client.get('/api/billing/status',headers=h).json()['mode']=='live'
    assert client.post('/api/billing/order',headers=h,json={'plan':'premium'}).status_code==403
    assert client.post('/api/billing/recurring',headers=h,json={'plan':'premium'}).status_code==403

def test_live_monthly_subscription_authorization_charge_and_cancel(client,monkeypatch):
    import hmac,hashlib
    from datetime import datetime,timezone,timedelta
    from app import live_billing
    from app.accounts import AccountVerification
    from app.main import Subscription
    from app.live_recurring import LiveAgreement,LiveCharge
    h=reg(client,'monthlybuyer@example.com')
    monkeypatch.setenv('SPARDHAAI_PAYMENT_MODE','live')
    monkeypatch.setenv('RAZORPAY_LIVE_KEY_ID','rzp_live_SyntheticTestOnly')
    monkeypatch.setenv('RAZORPAY_LIVE_KEY_SECRET','synthetic-secret')
    monkeypatch.setenv('RAZORPAY_LIVE_WEBHOOK_SECRET','synthetic-webhook')
    monkeypatch.setenv('RAZORPAY_LIVE_PREMIUM_PLAN_ID','plan_MonthlyPremium')
    monkeypatch.setattr(live_billing,'gates',lambda db:{'ready':True,'checks':{},'mode':'live','reviewed_questions':100,'minimum_reviewed_questions':100})
    now=int(datetime.now(timezone.utc).timestamp());provider_sub={};provider_pay={};created=[]
    def provider(path,payload=None):
        if path=='plans/plan_MonthlyPremium':return {'id':'plan_MonthlyPremium','period':'monthly','interval':1,'item':{'amount':14900,'currency':'INR'}}
        if path=='subscriptions':
            created.append(payload);provider_sub.update(id='sub_MonthlyExample',plan_id=payload['plan_id'],status='created',current_end=now+30*86400)
            return dict(provider_sub)
        if path=='subscriptions/sub_MonthlyExample/cancel':
            provider_sub['status']='active';provider_sub['cancel_at_cycle_end']=True;return dict(provider_sub)
        if path=='subscriptions/sub_MonthlyExample':return dict(provider_sub)
        if path=='payments/pay_MonthlyExample':return dict(provider_pay)
        raise AssertionError(path)
    monkeypatch.setattr(live_billing,'provider',provider)
    with SessionLocal() as db:
        uid=db.query(User).filter_by(email='monthlybuyer@example.com').one().id
        db.add(AccountVerification(user_id=uid,verified_at=datetime.utcnow()))
        db.query(Subscription).filter_by(user_id=uid).one()
        db.commit()
    policy=live_billing.POLICY_VERSION
    response=client.post('/api/billing/live/recurring',headers=h,json={'plan':'premium','accepted_terms':True,'policy_version':policy})
    assert response.status_code==200,response.text
    assert created[0]['total_count']==120 and created[0]['plan_id']=='plan_MonthlyPremium'
    assert client.get('/api/billing/status',headers=h).json()['active'] is False
    assert client.get('/api/billing/live/recurring',headers=h).json()['agreements'][0]['status']=='created'
    provider_pay.update(id='pay_MonthlyExample',subscription_id='sub_MonthlyExample',status='captured',amount=14900,currency='INR')
    event={'event':'subscription.charged','payload':{'subscription':{'entity':dict(provider_sub)},'payment':{'entity':{'id':'pay_MonthlyExample'}}}}
    raw=json.dumps(event).encode()
    sent=client.post('/api/billing/live/webhook',content=raw,headers={'X-Razorpay-Signature':hmac.new(b'synthetic-webhook',raw,hashlib.sha256).hexdigest(),'X-Razorpay-Event-Id':'evt_monthly_charge'})
    assert sent.status_code==200,sent.text
    status=client.get('/api/billing/status',headers=h).json()
    assert status['active'] and status['plan']=='premium' and status['billing_type']=='monthly_recurring'
    assert len(client.get('/api/billing/live/recurring',headers=h).json()['charges'])==1
    canceled=client.post('/api/billing/live/recurring/sub_MonthlyExample/cancel',headers=h,json={})
    assert canceled.status_code==200 and canceled.json()['cancel_at_period_end'] is True
    with SessionLocal() as db:
        agreement=db.get(LiveAgreement,'sub_MonthlyExample')
        assert agreement.cancel_at_period_end and agreement.policy_version==policy
        assert db.get(LiveCharge,'pay_MonthlyExample') is not None
def test_public_daily_challenge_uses_reviewed_content_and_grades_without_account(client, monkeypatch):
    from app import daily_challenge
    from app.question_generation import PREFIX
    monkeypatch.setattr(daily_challenge, 'india_day', lambda: '2026-12-14')
    assert client.get('/daily').status_code == 200
    assert client.get('/api/daily/challenge').json()['questions'] == []
    with SessionLocal() as db:
        ids=[]
        for i in range(5):
            q=Question(subject='Mathematics', exam='Group B', en=f'Test question {i}', mr=f'चाचणी प्रश्न {i}',options=json.dumps(['1','2','3','4']),correct=1,
                       explanation_en='Synthetic test explanation',explanation_mr='चाचणी स्पष्टीकरण',reviewed=True,source='Synthetic reviewed fixture')
            db.add(q);db.flush();ids.append(q.id)
        for source in ('Original illustrative sample; not official', 'Archived illustrative sample', PREFIX, 'Draft question'):
            db.add(Question(subject='Mathematics',exam='Group B',en='Excluded question',mr='वगळलेला प्रश्न',options=json.dumps(['1','2','3','4']),correct=0,explanation_en='Test',explanation_mr='चाचणी',reviewed=source!='Draft question',source=source))
        db.commit()
    data=client.get('/api/daily/challenge').json()
    assert data==client.get('/api/daily/challenge').json()
    assert len(data['questions'])==3
    assert all(q['id'] in ids and 'correct_index' not in q and 'explanation_en' not in q for q in data['questions'])
    assert client.post('/api/daily/grade',json={'token':data['token'],'answers':[0]}).status_code==422
    assert client.post('/api/daily/grade',json={'token':data['token'],'answers':[0,4,1]}).status_code==422
    graded=client.post('/api/daily/grade',json={'token':data['token'],'answers':[1,0,1]})
    assert graded.status_code==200 and graded.json()['score']==2 and graded.json()['total']==3
    assert graded.json()['results'][0]['correct_index']==1
    with SessionLocal() as db:
        q=db.get(Question,data['questions'][0]['id']);q.reviewed=False;db.commit()
    assert client.post('/api/daily/grade',json={'token':data['token'],'answers':[1,1,1]}).status_code==409
    monkeypatch.setattr(daily_challenge,'india_day',lambda:'2026-12-15')
    assert client.post('/api/daily/grade',json={'token':data['token'],'answers':[1,1,1]}).status_code==409


def test_study_coach_real_attempts_isolated_and_no_demo(client):
    from app.question_generation import PREFIX
    h=reg(client,'coach1@example.com');other=reg(client,'coach2@example.com')
    assert client.get('/api/coach/overview').status_code==401
    assert client.get('/api/coach/overview',headers=h).json()['available']==0
    with SessionLocal() as db:
        ids=[]
        for i in range(6):
            q=Question(subject='Polity' if i<3 else 'History',exam='Group B',
                       en=f'Test question {i}',mr=f'चाचणी प्रश्न {i}',options=json.dumps(['A','B','C','D']),
                       correct=2,explanation_en='Synthetic test explanation',explanation_mr='चाचणी स्पष्टीकरण',reviewed=True,source='Synthetic reviewed fixture')
            db.add(q);db.flush();ids.append(q.id)
        for source,reviewed in [('Archived illustrative sample',True),(PREFIX,True),('Private draft',False)]:
            db.add(Question(subject='Polity',exam='Group B',en='Excluded',mr='वगळा',options=json.dumps(['A','B','C','D']),
                            correct=2,explanation_en='Test',explanation_mr='चाचणी',reviewed=reviewed,source=source))
        db.commit()
    assert client.get('/api/coach/overview?exam=Group%20C',headers=h).json()['available']==0
    assert client.post('/api/attempts',headers=h,json={'question_id':ids[0],'selected':0}).status_code==200
    assert client.post('/api/attempts',headers=h,json={'question_id':ids[1],'selected':2}).status_code==200
    assert client.post('/api/attempts',headers=other,json={'question_id':ids[2],'selected':0}).status_code==200
    overview=client.get('/api/coach/overview',headers=h).json()
    assert (overview['available'],overview['attempted'],overview['due'],overview['unseen'])==(6,2,1,4)
    assert overview['focus'] is None
    second=client.get('/api/coach/overview',headers=other).json()
    assert (second['attempted'],second['due'])==(1,1)
    revision=client.get('/api/coach/session?mode=revision',headers=h).json()
    assert [q['id'] for q in revision['questions']]==[ids[0]]
    session=client.get('/api/coach/session?count=10',headers=h).json()
    assert session['mix']=={'revision':1,'new':4}
    assert all('correct' not in q and 'explanation_en' not in q and q['id'] in ids for q in session['questions'])
    assert ids[1] not in [q['id'] for q in session['questions']]
    assert client.post('/api/attempts',headers=h,json={'question_id':ids[0],'selected':2}).status_code==200
    assert client.get('/api/coach/overview',headers=h).json()['due']==0


def test_free_ai_opt_in_failover_cache_and_quota(client,monkeypatch):
    from app import free_ai, rag, main, rate_limit
    free_ai.CACHE.clear();free_ai.COOLDOWN.clear()
    h=reg(client,'student@example.com')
    with SessionLocal() as db:
        public=main.Source(title='River geography',body='Godavari is a river flowing through Maharashtra.',reviewed=True,url='https://maharashtra.gov.in/')
        private=main.Source(title='Unpublished source',body='Godavari private OCR must not be sent upstream.',reviewed=False,url='https://maharashtra.gov.in/')
        personal=main.Source(title='Private licensed source',body='Godavari is a major river.',reviewed=True,url='https://example.org/')
        db.add_all([public,private,personal]);db.commit();sid=public.id
    monkeypatch.setenv('ENABLE_FREE_AI','true')
    monkeypatch.setenv('FREE_AI_PRIMARY','gemini')
    monkeypatch.setenv('ALLOW_BILLABLE_AI','true')
    monkeypatch.setenv('ENABLE_VECTOR_RAG','true')
    monkeypatch.setenv('GEMINI_API_KEY','fake')
    monkeypatch.setenv('GEMINI_FREE_PROJECT_CONFIRMED','true')
    monkeypatch.setenv('OPENROUTER_API_KEY','fake')
    monkeypatch.setenv('OPENAI_API_KEY','fake')
    def forbidden(*args):pytest.fail('paid request must never be called')
    monkeypatch.setattr(main,'external_answer',forbidden)
    monkeypatch.setattr(rag,'embed',forbidden)
    calls=[]
    def generation(provider,model,key,question,evidence,language):
        calls.append(provider)
        assert len(evidence)==1 and evidence[0]['id']==sid
        if provider=='gemini':raise TimeoutError()
        return json.dumps({'answer':f'Godavari river flows through Maharashtra. [{sid}]','evidence':[{'id':str(sid),'quote':public_text}]})
    public_text='Godavari is a river flowing through Maharashtra.'
    monkeypatch.setattr(free_ai,'request_generation',generation)
    prompt={'question':'Godavari river','language':'en'}
    status=client.get('/api/tutor/status',headers=h).json()
    assert status['free_generation_enabled'] and not status['external_embeddings_enabled']
    assert client.post('/api/tutor',headers=h,json=prompt).json()['mode']=='local_source_excerpt'
    assert calls==[]
    prompt['allow_external']=True
    d=client.post('/api/tutor',headers=h,json=prompt).json()
    assert d['mode']=='free_openrouter' and not d['cached'] and calls==['gemini','openrouter']
    assert [x['provider'] for x in d['ai_route']]==['gemini','openrouter']
    assert d['ai_route'][-1]['outcome']=='validated_generation'
    assert client.post('/api/tutor',headers=h,json=prompt).json()['cached']
    assert calls==['gemini','openrouter']
    monkeypatch.setattr(rate_limit,'allow',lambda *a:False)
    # Call the router directly: HTTP middleware may also use the quota helper.
    with SessionLocal() as db:
        hits=rag.retrieve_hits('Godavari river',db)
        from app.local_rag import local_answer
        fallback=local_answer('Godavari river',hits,'en')
        assert free_ai.answer_or_local(999,'Godavari river','en',hits,fallback,True)['mode']==fallback['mode']
        assert free_ai.answer_or_local(999,'Godavari river my email me@example.com','en',hits,fallback,True)==fallback
    assert calls==['gemini','openrouter']
    free_ai.CACHE.clear();free_ai.COOLDOWN.clear()


def test_pro_test_order_reconcile_refund_and_stale_replay(client,monkeypatch):
    import io,hmac,hashlib
    from app import main,billing_ops
    monkeypatch.setenv('RAZORPAY_KEY_ID','rzp_test_fake')
    monkeypatch.setenv('RAZORPAY_KEY_SECRET','test-secret')
    monkeypatch.setenv('RAZORPAY_WEBHOOK_SECRET','webhook-secret')
    monkeypatch.setenv('SPARDHAAI_PAYMENT_MODE','test')
    h=reg(client,'pro-test@example.com');other=reg(client,'other@example.com')
    calls=[]
    def provider(req,timeout):
        payload=json.loads(req.data);calls.append(payload['amount'])
        return io.BytesIO(json.dumps({'id':'order_ProTest','amount':payload['amount'],'currency':'INR'}).encode())
    monkeypatch.setattr(main,'urlopen',provider)
    r=client.post('/api/billing/order',headers=h,json={'plan':'pro'})
    assert r.status_code==200 and r.json()['amount']==29900 and r.json()['mode']=='test'
    assert calls==[29900]
    path='/api/billing/test/reconcile';body={'order_id':'order_ProTest'}
    assert client.post(path,headers=other,json=body).status_code==404
    assert client.post(path,json=body).status_code==401
    payment={'id':'pay_ProTest','order_id':'order_ProTest','status':'captured','amount':29900,'currency':'INR','amount_refunded':0}
    monkeypatch.setattr(billing_ops,'fetch_order_payments',lambda oid:[])
    assert client.post(path,headers=h,json=body).json()['state']=='pending'
    monkeypatch.setattr(billing_ops,'fetch_order_payments',lambda oid:[payment])
    monkeypatch.setattr(billing_ops,'fetch_payment',lambda pid:dict(payment))
    assert client.post(path,headers=h,json=body).json()['state']=='captured'
    assert client.get('/api/billing/status',headers=h).json()['plan']=='pro'
    assert client.get('/api/billing/history',headers=h).json()[0]['state']=='captured'
    payment['amount_refunded']=500
    assert client.post(path,headers=h,json=body).json()['state']=='partially_refunded'
    assert client.get('/api/billing/status',headers=h).json()['active']
    payment.update(amount_refunded=29900,status='refunded')
    assert client.post(path,headers=h,json=body).json()['state']=='refunded'
    assert not client.get('/api/billing/status',headers=h).json()['active']
    assert client.get('/api/billing/history',headers=h).json()[0]['state']=='refunded'
    payment.update(amount_refunded=0,status='captured')
    assert client.post(path,headers=h,json=body).json()['state']=='refunded'
    assert not client.get('/api/billing/status',headers=h).json()['active']
    assert client.get('/api/billing/history',headers=h).json()[0]['paid'] is False
    assert calls==[29900]
    assert client.get('/api/billing/history',headers=other).json()==[]


def test_email_provider_brevo_http_payload_and_fail_closed(client,monkeypatch):
    from app import accounts,rate_limit
    import io
    monkeypatch.setenv('MAIL_PROVIDER','brevo')
    monkeypatch.setenv('BREVO_API_KEY','synthetic-only')
    monkeypatch.setenv('SMTP_FROM','SpardhaAI <sender@example.com>')
    monkeypatch.setenv('APP_PUBLIC_URL','https://study.example.com')
    calls=[]
    def send(req,timeout):
        calls.append((req.full_url,json.loads(req.data)))
        assert req.get_header('Api-key')=='synthetic-only'
        return io.BytesIO(b'{"messageId":"synthetic-message"}')
    monkeypatch.setattr(accounts,'urlopen',send)
    monkeypatch.setattr(rate_limit,'allow',lambda *a:True)
    assert accounts.mail_ready() and accounts.mail_provider()=='brevo'
    accounts.send_mail('student@example.com','verify','synthetic-code-not-real')
    assert calls[0][0]=='https://api.brevo.com/v3/smtp/email'
    assert calls[0][1]['sender']=={'name':'SpardhaAI','email':'sender@example.com'}
    assert calls[0][1]['to']==[{'email':'student@example.com'}]
    assert 'https://study.example.com/#verify-email=synthetic-code-not-real' in calls[0][1]['textContent']
    monkeypatch.setattr(rate_limit,'allow',lambda *a:False)
    assert not accounts.reserve_mail_quota()
    assert len(calls)==1
    monkeypatch.delenv('BREVO_API_KEY')
    monkeypatch.setenv('RESEND_API_KEY','not-fallback')
    assert not accounts.mail_ready()
    monkeypatch.setenv('APP_PUBLIC_URL','https://[invalid')
    assert not accounts.mail_ready()

def test_offline_review_batch_preview_atomicity_permissions_and_replay(client):
    from app.pyq_packet import CATALOG_VERSION,item_key
    from app.main import Audit
    adm=reg(client,'admin@example.com');student=reg(client,'offline-review@example.test')
    a=synthetic_bank_packet(number=12);b=synthetic_bank_packet(number=13)
    fig=synthetic_bank_packet(number=14,diagram=True)
    mirror=synthetic_bank_packet(number=15,mirror=True)
    records=[a,b,fig,mirror]
    assert client.post('/api/admin/review-bank/catalog',json=bank_catalog_payload(records),headers=adm).status_code==200
    assert client.post('/api/admin/review-bank/stage',json={'catalog_version':CATALOG_VERSION,'records':records},headers=adm).status_code==200
    def decision(x,**kw):return {'item_key':item_key(x),**bank_approval(x,**kw)}
    def payload(rows,confirm=False):return {'catalog_version':CATALOG_VERSION,'records':rows,'confirm_publication':confirm}
    path='/api/admin/review-bank/approve-batch'
    good=[decision(a),decision(b)]
    assert client.post(path,json=payload(good,True),headers=student).status_code==403
    preview=client.post(path,json=payload(good),headers=adm)
    assert preview.status_code==200,preview.text
    assert preview.json()['eligible']==2 and preview.json()['preview'] and preview.json()['published']==0
    assert client.get('/api/questions',headers=student).json()['questions']==[]
    for other in [decision(b,checked_paper=False),decision(fig),decision(mirror,official_key_reference='https://mpsc.gov.in/key'),decision(b,digest='0'*64)]:
        resp=client.post(path,json=payload([decision(a),other],True),headers=adm)
        assert resp.status_code in (409,422),resp.text
        assert client.get('/api/questions',headers=student).json()['questions']==[]
    assert client.post(path,json=payload([decision(a),decision(a)],True),headers=adm).status_code==422
    assert client.post(path,json=payload([decision(a,checked_paper='true')],True),headers=adm).status_code==422
    result=client.post(path,json=payload(good,True),headers=adm)
    assert result.status_code==200,result.text
    assert result.json()['published']==2
    assert len(client.get('/api/questions',headers=student).json()['questions'])==2
    repeat=client.post(path,json=payload(good,True),headers=adm)
    assert repeat.json()['published']==0 and repeat.json()['already_published']==2
    with SessionLocal() as db:
        approvals=db.query(Audit).filter_by(action='approve_source_bound_question').all()
        assert len(approvals)==2 and all(json.loads(x.details)['method']=='offline_individual_attestation' for x in approvals)
    qid=next(x['question_id'] for x in result.json()['records'] if x['item_key']==item_key(a))
    assert client.patch(f'/api/admin/questions/{qid}/unpublish',headers=adm).status_code==200
    assert client.post(path,json=payload(good,True),headers=adm).status_code==409
    assert len(client.get('/api/questions',headers=student).json()['questions'])==1

def test_known_key_evidence_hold_blocks_individual_and_offline_approval(client):
    from app.pyq_packet import CATALOG_VERSION,item_key
    adm=reg(client,'admin@example.com');student=reg(client,'holdstudent@example.test')
    held=synthetic_bank_packet(number=40);okay=synthetic_bank_packet(number=39)
    assert client.post('/api/admin/review-bank/catalog',json=bank_catalog_payload([held,okay]),headers=adm).status_code==200
    assert client.post('/api/admin/review-bank/stage',json={'catalog_version':CATALOG_VERSION,'records':[held,okay]},headers=adm).status_code==200
    assert client.get('/api/admin/review-bank/'+item_key(held),headers=adm).json()['evidence_hold']
    assert client.get('/api/admin/review-bank?priority=true',headers=adm).json()['total']==1
    assert client.post('/api/admin/review-bank/'+item_key(held)+'/approve',headers=adm,json=bank_approval(held)).status_code==409
    batch={'catalog_version':CATALOG_VERSION,'records':[{'item_key':item_key(p),**bank_approval(p)} for p in (held,okay)],'confirm_publication':True}
    assert client.post('/api/admin/review-bank/approve-batch',headers=adm,json=batch).status_code==409
    assert client.get('/api/questions',headers=student).json()['questions']==[]

def test_prepared_batch_owner_preview_and_atomic_publication(client):
    import hashlib,copy
    from app.candidate_review import CandidateApproval
    h=reg(client,'student@example.com'); adm=reg(client,'admin@example.com')
    paper='c'*64; key='d'*64; source='Isolated synthetic paper fixture'
    raw='Synthetic source text'
    def ref(n):return hashlib.sha256((paper+':A:'+str(n)).encode()).hexdigest()
    candidates=[{'source':source,'page':3,'number':n,'reference_id':ref(n),'raw_bilingual_question':raw,'suggested_answer_index':1} for n in (1,2)]
    assert client.post('/api/admin/import/candidates',headers=adm,json={'candidates':candidates}).json()['inserted']==2
    records=[]; evidence=[]
    for n in (1,2):
        draft={'subject':'Mathematics','exam':'Group B','en':f'Synthetic fixture question {n}?','mr':f'चाचणीसाठी प्रश्न {n}?','options':['One','Two','Three','Four'],'correct':1,'explanation_en':'Only a test.','explanation_mr':'फक्त चाचणी.','source':'Synthetic fixture for tests'}
        row={'reference_id':ref(n),'source':source,'page':3,'number':n,'text_sha256':hashlib.sha256(raw.encode()).hexdigest()}
        evidence.append(dict(row,evidence={'paper_sha256':paper,'record_key':'A:'+str(n),'exam':'Group B','year':'2026','key_status':'publisher_pair_byte_match_ocr_pending','booklet':'A','number':n,'paper_url':'https://mpsc.gov.in/test-paper','key_url':'https://mpsc.gov.in/test-key','key_sha256':key,'key_page':1,'key_option_one_based':2}))
        records.append(dict(row,question=draft,checked_visual_source=True,checked_key_row=True))
    path='/api/admin/content-quality'
    bundle={'records':[dict(r,evidence=e['evidence']) for r,e in zip(records,evidence)]}
    assert client.post(path+'/stage-bundle',headers=h,json=bundle).status_code==403
    duplicate={'records':[bundle['records'][0]]*2}
    assert client.post(path+'/stage-bundle',headers=adm,json=duplicate).status_code==422
    invalid=copy.deepcopy(bundle);invalid['records'][1]['question']['correct']=0
    result=client.post(path+'/stage-bundle',headers=adm,json=invalid)
    assert result.status_code==422,result.text
    # Both evidence and preparation must roll back on a later invalid row.
    assert client.get(path,headers=adm).json()['evidence_status']=={'missing_structured_evidence':2}
    assert client.get('/api/admin/overview',headers=adm).json()['questions']==len(SAMPLES)
    staged=client.post(path+'/stage-bundle',headers=adm,json=bundle)
    assert staged.status_code==200,staged.text
    assert staged.json()['attached']==2 and staged.json()['prepared']==2 and staged.json()['published']==0
    repeat=client.post(path+'/stage-bundle',headers=adm,json=bundle)
    assert repeat.status_code==200,repeat.text
    assert repeat.json()['unchanged']==2 and repeat.json()['already']==2
    assert repeat.json()['preview_digest']==staged.json()['preview_digest']
    payload={'records':records}
    assert client.post(path+'/publication-preview',headers=h,json=payload).status_code==403
    preview=client.post(path+'/publication-preview',headers=adm,json=payload)
    assert preview.status_code==200,preview.text
    p=preview.json(); assert p['count']==2 and p['published']==0
    assert client.get('/api/questions?year=2026',headers=h).json()['questions']==[]
    rejected=copy.deepcopy(payload);rejected['records'][1]['question']['correct']=0
    assert client.post(path+'/publication-preview',headers=adm,json=rejected).status_code==409
    assert client.get('/api/questions?year=2026',headers=h).json()['questions']==[]
    confirm=dict(payload,preview_digest=p['preview_digest'],accepts_documented_checks=True,confirms_redistribution_rights=True,approves_publication=True)
    assert client.post(path+'/publish-prepared',headers=h,json=confirm).status_code==403
    assert client.post(path+'/publish-prepared',headers=adm,json=dict(confirm,confirms_redistribution_rights=False)).status_code==422
    assert client.post(path+'/publish-prepared',headers=adm,json=dict(confirm,preview_digest='a'*64)).status_code==409
    # A changed question must invalidate the entire batch.
    qid=p['questions'][1]['question_id']
    changed=copy.deepcopy(records[1]['question']);changed['explanation_en']='Changed after preview.'
    assert client.patch(f'/api/admin/questions/{qid}',headers=adm,json=changed).status_code==200
    assert client.post(path+'/publish-prepared',headers=adm,json=confirm).status_code==409
    assert client.get('/api/questions?year=2026',headers=h).json()['questions']==[]
    assert client.patch(f'/api/admin/questions/{qid}',headers=adm,json=records[1]['question']).status_code==200
    published=client.post(path+'/publish-prepared',headers=adm,json=confirm)
    assert published.status_code==200,published.text
    assert published.json()['published']==2
    assert len(client.get('/api/questions?year=2026',headers=h).json()['questions'])==2
    with SessionLocal() as db:
        assert db.query(CandidateApproval).count()==2
    assert client.post(path+'/publish-prepared',headers=adm,json=confirm).status_code==409
    assert client.post(path+'/stage-bundle',headers=adm,json=bundle).status_code==409
    assert len(client.get('/api/questions?year=2026',headers=h).json()['questions'])==2

def test_safe_email_diagnostics(client,monkeypatch):
    from app import accounts
    from urllib.error import HTTPError
    from io import BytesIO
    def error(status,body):
        return HTTPError('https://api.brevo.com/v3/smtp/email',status,'failure',{},BytesIO(body))
    assert accounts.classify_mail_error(error(401,b'{"message":"IP address not authorized 192.0.2.42"}'))==('provider_ip_rejected',401)
    assert accounts.classify_mail_error(error(403,b'{"message":"sender not verified"}'))==('sender_or_domain_rejected',403)
    assert accounts.classify_mail_error(error(401,b'{"message":"invalid key"}'))==('provider_authentication_rejected',401)
    assert accounts.classify_mail_error(error(429,b'{}'))==('provider_rate_limited',429)
    student=reg(client,'mail-diagnostic-student@example.com')
    owner=reg(client,'admin@example.com')
    monkeypatch.setenv('APP_PUBLIC_URL','https://study.example.com')
    monkeypatch.setenv('MAIL_PROVIDER','brevo')
    monkeypatch.setenv('BREVO_API_KEY','synthetic-private-key')
    monkeypatch.setenv('SMTP_FROM','sender@example.com')
    def fail(*args):
        raise error(401,b'{"message":"IP address not authorized: synthetic-private-key, mail-diagnostic-student@example.com"}')
    monkeypatch.setattr(accounts,'send_mail',fail)
    monkeypatch.setattr(accounts,'reserve_mail_quota',lambda:True)
    result=client.post('/api/auth/email/request',headers=student)
    assert result.status_code==503 and result.json()['detail']=='Email delivery temporarily unavailable. Try again later.'
    assert client.get('/api/admin/operations',headers=student).status_code==403
    diag=client.get('/api/admin/operations',headers=owner).json()['mail_diagnostic']
    assert diag['category']=='provider_ip_rejected' and diag['http_status']==401
    assert 'synthetic-private-key' not in json.dumps(diag) and 'mail-diagnostic-student' not in json.dumps(diag)

def test_ai_admin_probe_privacy_and_auth(client,monkeypatch):
    from app import free_ai,rate_limit
    from io import BytesIO
    from urllib.error import HTTPError
    free_ai.COOLDOWN.clear()
    free_ai.DIAGNOSTICS.clear()
    student=reg(client,'ai-probe-student@example.com')
    owner=reg(client,'admin@example.com')
    monkeypatch.setenv('ENABLE_FREE_AI','true')
    monkeypatch.setenv('OPENROUTER_API_KEY','synthetic-private-key')
    def accepted(provider,model,key,question,evidence,language):
        assert provider=='openrouter' and model=='openrouter/free'
        assert 'student' not in question and len(evidence)==1 and evidence[0]['id']=='1'
        return json.dumps({'answer':'The test color is blue [1].','evidence':[{'id':'1','quote':'blue as the test color'}]})
    monkeypatch.setattr(free_ai,'request_generation',accepted)
    assert client.post('/api/admin/operations/ai-probe/openrouter',headers=student).status_code==403
    outcome=client.post('/api/admin/operations/ai-probe/openrouter',headers=owner).json()
    assert outcome['category']=='validated_generation'
    def rejected(*args):
        raise HTTPError('https://openrouter.ai/api/v1/chat/completions',404,'error',{},BytesIO(b'{"message":"No endpoints found matching your data policy; secret synthetic-private-key"}'))
    monkeypatch.setattr(free_ai,'request_generation',rejected)
    outcome=client.post('/api/admin/operations/ai-probe/openrouter',headers=owner).json()
    assert outcome['category']=='no_eligible_provider_or_privacy_route' and outcome['http_status']==404
    assert 'synthetic-private-key' not in json.dumps(outcome)
    assert client.get('/api/admin/operations',headers=owner).json()['ai_diagnostics']['openrouter']['category']=='no_eligible_provider_or_privacy_route'
    free_ai.COOLDOWN.clear()
    free_ai.DIAGNOSTICS.clear()

def test_tutor_format_instructions_bilingual_and_admin_quota(client,monkeypatch):
    from app import free_ai,main,rate_limit
    from urllib.error import HTTPError
    from io import BytesIO
    free_ai.CACHE.clear();free_ai.COOLDOWN.clear()
    owner=reg(client,'admin@example.com')
    student=reg(client,'quota-student@example.com')
    excerpt='Article 280 establishes the Finance Commission. It advises the President on tax revenue sharing between the Union and States, financial grants to States, and measures to strengthen Panchayat and municipality finances.'
    with SessionLocal() as db:
        source=main.Source(title='Finance Commission',body=excerpt,reviewed=True,url='https://fincomindia.nic.in/constitutional-provisions')
        db.add(source);db.commit();sid=source.id
        for email in ('admin@example.com','quota-student@example.com'):
            uid=db.query(User.id).filter_by(email=email).scalar()
            db.add_all([main.Audit(actor_id=uid,action='tutor_request',details='') for _ in range(5)])
        db.commit()
    monkeypatch.setenv('ENABLE_FREE_AI','true')
    monkeypatch.setenv('OPENROUTER_API_KEY','fake')
    monkeypatch.delenv('GEMINI_FREE_PROJECT_CONFIRMED',raising=False)
    calls=[]
    def generation(provider,model,key,question,evidence,language):
        assert provider=='openrouter' and model=='openrouter/free'
        assert language=='mr' and evidence[0]['id']==sid
        calls.append(provider)
        if len(calls)==1:return 'invalid json from model'
        mr_id=str(sid).translate(str.maketrans('0123456789','०१२३४५६७८९'))
        return json.dumps({'answer':f'कलम २८० नुसार वित्त आयोग स्थापन होतो. [{mr_id}]','evidence':[{'id':mr_id,'span':'१'}]})
    monkeypatch.setattr(free_ai,'request_generation',generation)
    prompt={'question':'Explain the Finance Commission under Article 280 with an example in Marathi.','language':'en','allow_external':True}
    assert client.get('/api/tutor/quota',headers=student).json()['remaining']==0
    assert client.post('/api/tutor',headers=student,json=prompt).status_code==429
    quota=client.get('/api/tutor/status',headers=owner).json()['tutor_quota']
    assert quota['limit']==30 and quota['remaining']==25 and quota['admin_test_allowance']
    result=client.post('/api/tutor',headers=owner,json=prompt).json()
    assert result['mode']=='free_openrouter'
    assert result['citations'][0]['supporting_quotes']==['Article 280 establishes the Finance Commission.']
    assert calls==['openrouter','openrouter']
    assert client.get('/api/tutor/quota',headers=owner).json()['remaining']==24
    assert client.get('/api/tutor/quota').status_code==401
    assert client.post('/api/tutor',headers=owner,json={'question':'Finance Commission Article 281'}).json()['mode']=='no_verified_sources'
    assert calls==['openrouter','openrouter']
    free_ai.CACHE.clear();free_ai.COOLDOWN.clear()


def test_read_only_live_credentials_probe_and_rotation(client,monkeypatch):
    from app import live_billing
    owner=reg(client,'admin@example.com')
    student=reg(client,'probe-student@example.com')
    monkeypatch.setenv('SPARDHAAI_PAYMENT_MODE','test')
    monkeypatch.setenv('ENABLE_LIVE_CHECKOUT','false')
    monkeypatch.setenv('RAZORPAY_KEY_ID','rzp_test_SyntheticOnly')
    monkeypatch.setenv('RAZORPAY_KEY_SECRET','test-key')
    monkeypatch.setenv('RAZORPAY_WEBHOOK_SECRET','test-webhook')
    monkeypatch.setenv('RAZORPAY_LIVE_KEY_ID','rzp_live_SyntheticOnly')
    monkeypatch.setenv('RAZORPAY_LIVE_KEY_SECRET','live-key')
    monkeypatch.setenv('RAZORPAY_LIVE_WEBHOOK_SECRET','live-webhook')
    monkeypatch.setenv('RAZORPAY_LIVE_PREMIUM_PLAN_ID','plan_Premium')
    monkeypatch.setenv('RAZORPAY_LIVE_PRO_PLAN_ID','plan_Pro')
    calls=[]
    def mocked(path,payload=None):
        calls.append((path,payload))
        if path=='orders?count=1':
            assert payload is None
            return {'entity':'collection','items':[{'id':'private-order-example','notes':{'private':'never-return'}}]}
        plan=path.split('/')[-1]
        amount=14900 if plan=='plan_Premium' else 29900
        return {'id':plan,'period':'monthly','interval':1,'item':{'amount':amount,'currency':'INR'}}
    monkeypatch.setattr(live_billing,'provider',mocked)
    path='/api/admin/billing/live-credentials-probe'
    assert client.post(path,headers=student).status_code==403
    assert client.get('/api/admin/billing/readiness',headers=owner).json()['checks']['live_api_probe_verified'] is False
    result=client.post(path,headers=owner).json()
    assert result['verified'] and result['category']=='read_only_api_verified'
    assert calls[0]==('orders?count=1',None) and len(calls)==3
    assert 'private-order-example' not in json.dumps(result) and 'live-key' not in json.dumps(result)
    r=client.get('/api/admin/billing/readiness',headers=owner).json()
    assert r['checks']['live_api_probe_verified'] and r['checks']['test_credentials_separated']
    assert not r['ready'] and r['orders']==0 and not r['checks']['checkout_switch']
    monkeypatch.setenv('RAZORPAY_LIVE_KEY_SECRET','rotated-key')
    assert not client.get('/api/admin/billing/readiness',headers=owner).json()['checks']['live_api_probe_verified']
    monkeypatch.setenv('RAZORPAY_LIVE_WEBHOOK_SECRET','test-webhook')
    assert not client.get('/api/admin/billing/readiness',headers=owner).json()['checks']['test_credentials_separated']
    assert client.get('/api/billing/status',headers=student).json()['mode']=='test'


def test_study_home_real_attempts_isolation_and_cohort(client):
    from app.main import Attempt
    from datetime import datetime,timedelta
    h=reg(client,'study-home@example.com')
    other=reg(client,'other-home@example.com')
    owner=reg(client,'admin@example.com')
    assert client.get('/api/study/home').status_code==401
    assert client.get('/api/admin/study-engagement',headers=h).status_code==403
    with SessionLocal() as db:
        u=db.query(User).filter_by(email='study-home@example.com').one()
        u.created_at=datetime.utcnow()-timedelta(days=8)
        q=db.query(Question).first()
        q.reviewed=True;q.source='Verified study source'
        q2=db.query(Question).filter(Question.id!=q.id).first()
        uid,qid,qid2=u.id,q.id,q2.id
        # Duplicate attempts on the same day count only once. Demo attempts do not count.
        db.add_all([Attempt(user_id=uid,question_id=qid,selected=0,correct=True),
                    Attempt(user_id=uid,question_id=qid,selected=0,correct=True),
                    Attempt(user_id=uid,question_id=qid2,selected=0,correct=False),
                    Attempt(user_id=uid,question_id=qid,selected=0,correct=True,created_at=u.created_at+timedelta(days=1))])
        db.commit()
    p=client.get('/api/study/home',headers=h).json()
    assert p['today_distinct']==1 and p['xp']==10 and p['distinct_questions']==1
    assert p['available']==1 and p['mode']=='rule_based'
    assert client.get('/api/study/home',headers=other).json()['xp']==0
    for k in ('user_id','email','correct_index','explanation_en','questions'):assert k not in p
    a=client.get('/api/admin/study-engagement',headers=owner).json()
    assert a['cohort_accounts']==2 and a['activated']==1 and a['retention']['1']=={'eligible':1,'returned':1}
    assert 'study-home@example.com' not in json.dumps(a)
    with SessionLocal() as db:
        db.get(Question,qid).reviewed=False;db.commit()
    assert client.get('/api/study/home',headers=h).json()['xp']==0


def test_pwa_public_routes_and_no_private_cache(client):
    r=client.get('/manifest.webmanifest')
    assert r.status_code==200 and r.json()['start_url']=='/' and r.json()['display']=='standalone'
    for icon in r.json()['icons']:assert client.get(icon['src']).status_code==200
    sw=client.get('/sw.js')
    assert sw.status_code==200 and sw.headers['service-worker-allowed']=='/'
    assert 'no-cache' in sw.headers['cache-control']
    assert "url.pathname.startsWith('/api/')" in sw.text
    assert client.get('/static/offline.html').status_code==200
    assert client.get('/static/offline.js').status_code==200
    assert 'manifest.webmanifest' in client.get('/').text
    assert 'manifest.webmanifest' in client.get('/daily').text
    assert client.get('/api/study/home').headers['cache-control']=='no-store'

def test_catalog_batch_is_private_idempotent_and_exact(client):
    a=reg(client,'admin@example.com');h=reg(client,'student@example.com')
    base='/api/admin/practice-catalog'
    assert client.post(base+'/stage',headers=h).status_code==403
    r=client.post(base+'/stage',headers=a)
    assert r.status_code==200 and r.json()['created']==200,r.text
    assert client.post(base+'/stage',headers=a).json()['created']==0
    assert client.get(base+'/preview',headers=h).status_code==403
    p=client.get(base+'/preview',headers=a).json()
    assert p['staged']==200 and p['approved']==0 and len(p['questions'])==20
    assert client.get('/api/questions?origin=generated',headers=h).json()['questions']==[]
    body={'ids':[q['id'] for q in p['questions']],'digest':p['digest'],'checked_bilingual':True,'checked_solution':True,'confirmed_not_official':True}
    assert client.post(base+'/approve',headers=h,json=body).status_code==403
    assert client.post(base+'/approve',headers=a,json=dict(body,checked_solution=False)).status_code==422
    assert client.post(base+'/approve',headers=a,json=dict(body,digest='0'*64)).status_code==409
    assert client.post(base+'/approve',headers=a,json=body).json()=={'approved':20,'official_pyq':False}
    assert client.post(base+'/approve',headers=a,json=body).status_code==409
    assert client.get(base+'/preview',headers=a).json()['approved']==20
    assert len(client.get('/api/questions?origin=generated&limit=1',headers=h).json()['questions'])>0
    assert client.get('/api/questions',headers=h).json()['questions']==[]
    assert client.get('/api/intelligence/patterns',headers=h).json()['verified_evidence_records']==0
    # Edited items are held, not silently re-approved.
    next_p=client.get(base+'/preview',headers=a).json()
    qid=next_p['questions'][0]['id']
    with SessionLocal() as db:
        q=db.get(Question,qid);q.explanation_en='Modified explanation';db.commit()
    assert client.get(base+'/preview',headers=a).json()['held_modified']==1
    stale=dict(body,ids=[q['id'] for q in next_p['questions']],digest=next_p['digest'])
    assert client.post(base+'/approve',headers=a,json=stale).status_code==409

def test_native_beta_checkout_blocked_and_web_unchanged(client):
    h=reg(client,'mobile@example.com')
    for path in ('order','recurring','live/order'):
        r=client.post('/api/billing/'+path,headers={**h,'User-Agent':'Android WebView SpardhaAIStudyBeta/1.0'},json={'plan':'premium'})
        assert r.status_code==403 and 'native study beta' in r.json()['detail']
    assert client.get('/api/me',headers={**h,'User-Agent':'Android WebView SpardhaAIStudyBeta/1.0'}).status_code==200
    assert client.get('/api/health').json()['release']==app.version

def test_group_c_pattern_catalog_auth_and_exact_batch(client):
    a=reg(client,'admin@example.com');h=reg(client,'student@example.com')
    base='/api/admin/practice-catalog';cid='spardha-original-pyq-patterns-v2';query='?catalog_id='+cid
    assert client.post(base+'/stage'+query,headers=h).status_code==403
    assert client.post(base+'/stage?catalog_id=unknown',headers=a).status_code==422
    assert client.post(base+'/stage'+query,headers=a).json()['created']==240
    assert client.post(base+'/stage'+query,headers=a).json()['created']==0
    assert client.get(base+'/preview',headers=a).json()['staged']==0
    p=client.get(base+'/preview'+query,headers=a).json()
    assert p['catalog']==cid and p['staged']==240 and p['approved']==0
    assert not client.get('/api/questions?origin=generated',headers=h).json()['questions']
    body={'ids':[q['id'] for q in p['questions']],'digest':p['digest'],'checked_bilingual':True,'checked_solution':True,'confirmed_not_official':True}
    assert client.post(base+'/approve',headers=a,json=body).status_code==409
    assert client.post(base+'/approve',headers=h,json=dict(body,catalog_id=cid)).status_code==403
    assert client.post(base+'/approve',headers=a,json=dict(body,catalog_id=cid)).json()=={'approved':20,'official_pyq':False}
    assert client.get(base+'/preview'+query,headers=a).json()['approved']==20
    assert not client.get('/api/questions',headers=h).json()['questions']
