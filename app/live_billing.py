"""Separate live Razorpay ledger and launch gates. New paid plans are monthly subscriptions."""
import hashlib,hmac,json,os,re,secrets
from datetime import datetime,timedelta
from base64 import b64encode
from urllib.request import Request,build_opener,HTTPRedirectHandler
from fastapi import Depends,HTTPException,Header,Request as WebRequest
from fastapi.responses import HTMLResponse
from sqlalchemy import Column,String,Integer,DateTime,ForeignKey
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel,Field
from html import escape
from .main import app,Base,engine,db_session,current_user,admin,User,Question,PRICES,VerifyPayment,ensure_schema,Audit,SECRET_KEY

POLICY_VERSION='2026-12-22-v3'
ORDER_ID=re.compile(r'^order_[A-Za-z0-9]{1,120}$')
PAY_ID=re.compile(r'^pay_[A-Za-z0-9]{1,120}$')
PAID=('paid','partially_refunded')

class LiveOrder(Base):
    __tablename__='live_payment_orders'
    id=Column(String(150),primary_key=True)
    user_id=Column(Integer,ForeignKey('users.id'),nullable=False,index=True)
    plan=Column(String(20),nullable=False)
    amount=Column(Integer,nullable=False)
    policy_version=Column(String(40),nullable=False)
    accepted_at=Column(DateTime,nullable=False)
    created_at=Column(DateTime,nullable=False,default=datetime.utcnow)
    state=Column(String(30),nullable=False,default='pending')
    payment_id=Column(String(150),unique=True)
    captured_at=Column(DateTime)
    access_from=Column(DateTime)
    expires_at=Column(DateTime)
    amount_refunded=Column(Integer,nullable=False,default=0)

class LiveEvent(Base):
    __tablename__='live_payment_events'
    id=Column(String(160),primary_key=True)
    event_type=Column(String(80),nullable=False)
    processed_at=Column(DateTime,nullable=False,default=datetime.utcnow)

ensure_schema(additive_group=(LiveOrder.__tablename__,LiveEvent.__tablename__))

def flag(name):return os.getenv(name,'').strip().lower()=='true'
def mode():return 'live' if os.getenv('SPARDHAAI_PAYMENT_MODE','test').strip().lower()=='live' else 'test'
def configured():
    return bool(re.fullmatch(r'rzp_live_[A-Za-z0-9]+',os.getenv('RAZORPAY_LIVE_KEY_ID','')) and os.getenv('RAZORPAY_LIVE_KEY_SECRET') and os.getenv('RAZORPAY_LIVE_WEBHOOK_SECRET'))
def test_credentials_separate():
    from .payment_config import is_test_key
    key=os.getenv('RAZORPAY_KEY_ID','');secret=os.getenv('RAZORPAY_KEY_SECRET','');webhook=os.getenv('RAZORPAY_WEBHOOK_SECRET','')
    return bool(is_test_key(key) and secret and webhook and
        secret!=os.getenv('RAZORPAY_LIVE_KEY_SECRET','') and webhook!=os.getenv('RAZORPAY_LIVE_WEBHOOK_SECRET',''))

def probe_fingerprint():
    if not configured():return None
    values=[os.getenv(k,'') for k in ('RAZORPAY_LIVE_KEY_ID','RAZORPAY_LIVE_KEY_SECRET','RAZORPAY_LIVE_WEBHOOK_SECRET',
                                      'RAZORPAY_LIVE_PREMIUM_PLAN_ID','RAZORPAY_LIVE_PRO_PLAN_ID')]
    return hmac.new(SECRET_KEY.encode(),('live_credential_probe\0'+json.dumps(values)).encode(),hashlib.sha256).hexdigest()

def live_probe_status(db):
    fingerprint=probe_fingerprint()
    if not fingerprint:return {'verified':False,'category':'credentials_not_configured','checked_at':None}
    row=db.query(Audit).filter(Audit.action=='live_credential_probe',Audit.details.startswith(fingerprint+':')).order_by(Audit.id.desc()).first()
    if not row:return {'verified':False,'category':'not_checked_for_current_credentials','checked_at':None}
    category=row.details.rsplit(':',1)[-1]
    return {'verified':category=='read_only_api_verified','category':category,'checked_at':iso(row.created_at)}

def merchant():
    return dict(name=os.getenv('BILLING_MERCHANT_NAME','').strip()[:200],address=os.getenv('BILLING_MERCHANT_ADDRESS','').strip()[:500],email=os.getenv('BILLING_SUPPORT_EMAIL','').strip()[:254])
def gates(db):
    from .accounts import mail_ready
    p=merchant()
    # Support address is explicitly supplied by owner for PUBLIC display.
    reviewed=db.query(Question).filter(Question.reviewed.is_(True),~Question.source.in_(('Original illustrative sample; not official','Archived illustrative sample'))).count()
    from .live_recurring import configured_plan_id
    recurring_plans=all(configured_plan_id(p) for p in PRICES)
    checks={'live_mode_selected':mode()=='live','checkout_switch':flag('ENABLE_LIVE_CHECKOUT'),
            'live_credentials':configured(),'test_credentials_separated':test_credentials_separate(),
            'live_subscription_plans_configured':recurring_plans,
            'live_api_probe_verified':live_probe_status(db)['verified'],'live_webhook_owner_configured':flag('RAZORPAY_LIVE_WEBHOOK_CONFIGURED'),
            'owner_launch_approved':flag('COMMERCIAL_LAUNCH_APPROVED'),
            'policies_approved':flag('PAYMENT_POLICIES_APPROVED'),
            'merchant_details':bool(p['name'] and p['address'] and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',p['email'])),
            'email_delivery_configured':mail_ready(),
            'test_flow_owner_confirmed':flag('RAZORPAY_TEST_FLOW_VERIFIED'),
            'production_backup_confirmed':flag('BILLING_BACKUP_VERIFIED'),
            'persistent_database':engine.dialect.name=='postgresql',
            'reviewed_content_minimum':reviewed>=100}
    return {'ready':all(checks.values()),'checks':checks,'reviewed_questions':reviewed,'minimum_reviewed_questions':100,'reviewed_shortfall':max(0,100-reviewed),'mode':mode(),'policy_version':POLICY_VERSION}

class PaymentNoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None

def provider(path,payload=None):
    if not configured():raise HTTPException(503,'Live reconciliation credentials are not configured')
    # Path components are always internally assembled from validated IDs.
    key=os.environ['RAZORPAY_LIVE_KEY_ID'];secret=os.environ['RAZORPAY_LIVE_KEY_SECRET']
    req=Request('https://api.razorpay.com/v1/'+path,data=json.dumps(payload).encode() if payload is not None else None,
        headers={'Authorization':'Basic '+b64encode((key+':'+secret).encode()).decode(),'Content-Type':'application/json'})
    try:
        with build_opener(PaymentNoRedirect()).open(req,timeout=8) as r:data=json.loads(r.read(1048577))
        if not isinstance(data,dict):raise ValueError()
        return data
    except Exception:raise HTTPException(502,'Live payment provider unavailable; retry or check payment history')

def iso(t):return t.isoformat()+'Z' if t else None
def active_order(db,uid,now=None):
    now=now or datetime.utcnow()
    return db.query(LiveOrder).filter(LiveOrder.user_id==uid,LiveOrder.state.in_(PAID),
        LiveOrder.access_from<=now,LiveOrder.expires_at>now).order_by(LiveOrder.expires_at.desc()).first()
def order_public(o):
    return {'order_id':o.id,'payment_id':o.payment_id,'plan':o.plan,'amount':o.amount,'currency':'INR',
            'paid':o.state in PAID,'state':o.state,'amount_refunded':o.amount_refunded,
            'created_at':iso(o.created_at),'access_from':iso(o.access_from),'expires_at':iso(o.expires_at),'mode':'live'}
def has_live_history(db,uid):
    return db.query(LiveOrder.id).filter(LiveOrder.user_id==uid).first() is not None
def live_history(db,uid):
    return [order_public(o) for o in db.query(LiveOrder).filter_by(user_id=uid).order_by(LiveOrder.created_at.desc()).limit(50)]
def status(db,uid):
    from .accounts import AccountVerification
    from .live_recurring import active_agreement
    agreement=active_agreement(db,uid);o=active_order(db,uid);ready=gates(db)['ready'];verified=bool(db.get(AccountVerification,uid))
    active=bool(agreement or o)
    plan=agreement.plan if agreement else o.plan if o else 'free'
    expires=agreement.last_cycle_end if agreement else o.expires_at if o else None
    return {'plan':plan,'active':active,'expires_at':iso(expires),'mode':'live',
            'billing_type':'monthly_recurring' if agreement else 'legacy_prepaid' if o else 'none',
            'cancel_at_period_end':bool(agreement and agreement.cancel_at_period_end),
            'checkout_available':ready and verified,'email_verified':verified,'policy_version':POLICY_VERSION,
            'notice':'Monthly subscription checkout available' if ready and verified else 'Verify your email' if ready else 'Live checkout not open'}

class Purchase(BaseModel):
    plan:str
    accepted_terms:bool=False
    policy_version:str=Field(max_length=40)
class ReconcileInput(BaseModel):
    order_id:str=Field(pattern=r'^order_[A-Za-z0-9]{1,120}$')

def order_for_user(db,uid,oid):
    o=db.query(LiveOrder).filter_by(id=oid,user_id=uid).first()
    if not o:raise HTTPException(404,'Order not found')
    return o

@app.post('/api/admin/billing/live-credentials-probe')
def live_credentials_probe(u=Depends(admin),db=Depends(db_session)):
    # Owner-only, read-only GET; never create an order or charge or expose the
    # merchant's order records. It is safe while the checkout switch is off.
    fingerprint=probe_fingerprint()
    if not fingerprint:return live_probe_status(db)
    from .rate_limit import allow
    if not allow('live_payment_probe',str(u.id),3,60):
        raise HTTPException(429,'Credential check rate limited; retry in a minute')
    try:
        response=provider('orders?count=1')
        api_ok=response.get('entity')=='collection' and isinstance(response.get('items'),list)
        plans_ok=True
        from .live_recurring import provider_plan_id
        for plan,amount in PRICES.items():
            pid=provider_plan_id(plan)
            if not re.fullmatch(r'plan_[A-Za-z0-9]{1,120}',pid):
                plans_ok=False;break
            details=provider('plans/'+pid);item=details.get('item') if isinstance(details,dict) else None
            if (details.get('id')!=pid or details.get('period')!='monthly' or details.get('interval')!=1
                    or not isinstance(item,dict) or item.get('amount')!=amount or item.get('currency')!='INR'):
                plans_ok=False;break
        category='read_only_api_verified' if api_ok and plans_ok else 'monthly_plan_missing_or_mismatched' if api_ok else 'unexpected_provider_response'
    except HTTPException:
        category='provider_rejected_or_unreachable'
    db.add(Audit(actor_id=u.id,action='live_credential_probe',details=fingerprint+':'+category));db.commit()
    return live_probe_status(db)

@app.get('/api/admin/billing/readiness')
def owner_readiness(u=Depends(admin),db=Depends(db_session)):
    result=gates(db)
    result['orders']=db.query(LiveOrder).count()
    result['captured']=db.query(LiveOrder).filter(LiveOrder.payment_id.is_not(None)).count()
    result['support_review']=db.query(LiveOrder).filter_by(state='closed_account_review').count()
    result['credential_probe']=live_probe_status(db)
    result['webhook_url']=(os.getenv('APP_PUBLIC_URL','https://spardhaai-api-pueo.onrender.com').rstrip('/')+'/api/billing/live/webhook')
    return result

@app.post('/api/billing/live/order')
def create(v:Purchase,u=Depends(current_user),db=Depends(db_session)):
    from .accounts import AccountVerification
    if v.plan not in PRICES:raise HTTPException(422,'Invalid plan')
    if not v.accepted_terms or v.policy_version!=POLICY_VERSION:raise HTTPException(422,'Accept the current payment terms first')
    if not gates(db)['ready']:raise HTTPException(503,'Live checkout is not open')
    if not flag('ENABLE_LEGACY_LIVE_PREPAID'):
        raise HTTPException(410,'Live prepaid checkout is retired. Use the monthly subscription plan.')
    db.query(User).filter_by(id=u.id).with_for_update().one()
    if not db.get(AccountVerification,u.id):raise HTTPException(403,'Verify your email before paying')
    # A double click/retry reuses the one pending order for 20 minutes.
    old=db.query(LiveOrder).filter(LiveOrder.user_id==u.id,LiveOrder.state=='pending',
        LiveOrder.created_at>datetime.utcnow()-timedelta(minutes=20)).order_by(LiveOrder.created_at.desc()).first()
    if old:
        if old.plan!=v.plan:raise HTTPException(409,'A recent pending order exists. Complete it or wait 20 minutes before selecting another plan.')
        o=old
    else:
        receipt='sp_'+secrets.token_hex(16)
        payload={'amount':PRICES[v.plan],'currency':'INR','receipt':receipt,'notes':{'product':'spardhaai_30_day','plan':v.plan}}
        d=provider('orders',payload);oid=d.get('id','')
        if not isinstance(oid,str) or not ORDER_ID.fullmatch(oid) or d.get('amount')!=payload['amount'] or d.get('currency')!='INR' or d.get('receipt')!=receipt:
            raise HTTPException(502,'Unexpected payment order')
        o=LiveOrder(id=oid,user_id=u.id,plan=v.plan,amount=payload['amount'],policy_version=POLICY_VERSION,accepted_at=datetime.utcnow())
        db.add(o);db.commit()
    return {'order_id':o.id,'key_id':os.environ['RAZORPAY_LIVE_KEY_ID'],'amount':o.amount,'currency':'INR','plan':o.plan,'mode':'live'}

def apply_payment(db,o,payment):
    """Caller holds the user lock. No commit here: event and grant commit together."""
    from .privacy import ClosedAccount
    pid=payment.get('id','')
    if not isinstance(pid,str) or not PAY_ID.fullmatch(pid) or payment.get('order_id')!=o.id or payment.get('amount')!=o.amount or payment.get('currency')!='INR':
        raise HTTPException(409,'Payment does not match the server order')
    if payment.get('status') not in ('captured','refunded'):
        raise HTTPException(409,'Payment not captured yet; refresh payment status later')
    refunded=payment.get('amount_refunded',0)
    if type(refunded) is not int or not 0<=refunded<=o.amount:raise HTTPException(409,'Invalid provider refund amount')
    if payment.get('status')=='refunded' and refunded!=o.amount:raise HTTPException(409,'Refund not confirmed')
    if o.payment_id and o.payment_id!=pid:raise HTTPException(409,'Order has a different captured payment')
    other=db.query(LiveOrder).filter(LiveOrder.payment_id==pid,LiveOrder.id!=o.id).first()
    if other:raise HTTPException(409,'Payment already linked')
    # A stale captured event must not undo a later refund.
    refunded=max(refunded,o.amount_refunded)
    o.amount_refunded=refunded
    if not o.payment_id:
        o.payment_id=pid;o.captured_at=datetime.utcnow()
    if refunded==o.amount:
        o.state='refunded'
        return order_public(o)
    if db.get(ClosedAccount,o.user_id):
        o.state='closed_account_review'
        return order_public(o)
    if o.state=='refunded':return order_public(o)
    if not o.access_from:
        # Each paid order has its own grant, so refunds never erase another order.
        now=datetime.utcnow()
        latest=db.query(LiveOrder).filter(LiveOrder.user_id==o.user_id,LiveOrder.id!=o.id,
            LiveOrder.state.in_(PAID),LiveOrder.expires_at>now).order_by(LiveOrder.expires_at.desc()).first()
        o.access_from=max(now,latest.expires_at) if latest else now
        o.expires_at=o.access_from+timedelta(days=30)
    o.state='partially_refunded' if refunded else 'paid'
    return order_public(o)

def lock_order(db,oid):
    row=db.get(LiveOrder,oid)
    if not row:return None
    db.query(User).filter_by(id=row.user_id).with_for_update().one()
    # Refresh after serializing all grants for this account.
    db.refresh(row,with_for_update=True)
    return row

@app.post('/api/billing/live/verify')
def verify(v:VerifyPayment,u=Depends(current_user),db=Depends(db_session)):
    order_for_user(db,u.id,v.order_id)
    if not configured():raise HTTPException(503,'Live reconciliation credentials unavailable')
    wanted=hmac.new(os.environ['RAZORPAY_LIVE_KEY_SECRET'].encode(),(v.order_id+'|'+v.payment_id).encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(wanted,v.signature):raise HTTPException(400,'Invalid payment signature')
    o=lock_order(db,v.order_id)
    p=provider('payments/'+v.payment_id)
    if p.get('id')!=v.payment_id:raise HTTPException(409,'Provider payment mismatch')
    result=apply_payment(db,o,p);db.commit();return result

@app.post('/api/billing/live/reconcile')
def reconcile_order(v:ReconcileInput,u=Depends(current_user),db=Depends(db_session)):
    order_for_user(db,u.id,v.order_id)
    o=lock_order(db,v.order_id)
    if o.payment_id:
        p=provider('payments/'+o.payment_id)
        if p.get('id')!=o.payment_id:raise HTTPException(409,'Provider payment mismatch')
    else:
        d=provider('orders/'+o.id+'/payments')
        items=d.get('items')
        if not isinstance(items,list):raise HTTPException(502,'Invalid payment lookup')
        matching=[p for p in items if isinstance(p,dict) and p.get('order_id')==o.id and p.get('status') in ('captured','refunded')]
        if not matching:return order_public(o)
        if len(matching)!=1:raise HTTPException(409,'Multiple captured payments; contact support')
        pid=matching[0].get('id','')
        if not isinstance(pid,str) or not PAY_ID.fullmatch(pid):raise HTTPException(502,'Invalid payment ID')
        p=provider('payments/'+pid)
        if p.get('id')!=pid:raise HTTPException(409,'Provider payment mismatch')
    out=apply_payment(db,o,p);db.commit();return out

def process_event(db,eid,event):
    if db.get(LiveEvent,eid):return {'received':True,'duplicate':True}
    kind=event.get('event')
    if isinstance(kind,str) and kind.startswith('subscription.'):
        if kind not in ('subscription.charged','subscription.activated','subscription.authenticated','subscription.cancelled',
                        'subscription.completed','subscription.halted','subscription.pending','subscription.paused','subscription.resumed'):
            return {'received':True,'ignored':True}
        from .live_recurring import reconcile_live_recurring
        result=reconcile_live_recurring(db,event)
        db.add(LiveEvent(id=eid,event_type=kind))
        try:db.commit()
        except IntegrityError:
            db.rollback()
            if db.get(LiveEvent,eid):return {'received':True,'duplicate':True}
            raise HTTPException(503,'Subscription event could not be persisted; retry')
        return result
    if kind not in ('payment.captured','refund.processed'):return {'received':True,'ignored':True}
    payload=event.get('payload')
    if not isinstance(payload,dict):raise HTTPException(400,'Invalid webhook payload')
    obj=payload.get('payment' if kind=='payment.captured' else 'refund',{})
    if not isinstance(obj,dict) or not isinstance(obj.get('entity'),dict):raise HTTPException(400,'Invalid webhook entity')
    entity=obj['entity'];pid=entity.get('id' if kind=='payment.captured' else 'payment_id')
    if not isinstance(pid,str) or not PAY_ID.fullmatch(pid):raise HTTPException(400,'Invalid payment ID')
    p=provider('payments/'+pid)
    if p.get('id')!=pid:raise HTTPException(409,'Provider payment mismatch')
    oid=p.get('order_id')
    if not isinstance(oid,str) or not ORDER_ID.fullmatch(oid):return {'received':True,'ignored':True}
    o=lock_order(db,oid)
    if not o:return {'received':True,'ignored':True}
    if db.get(LiveEvent,eid):return {'received':True,'duplicate':True}
    # Refetch under lock to protect against out-of-order refund/capture events.
    p=provider('payments/'+pid)
    if p.get('id')!=pid:raise HTTPException(409,'Provider payment mismatch')
    if kind=='refund.processed':
        refund_amount=entity.get('amount')
        if type(refund_amount) is not int or refund_amount<=0 or p.get('amount_refunded',0)<refund_amount:
            raise HTTPException(409,'Processed refund not yet confirmed by provider')
    apply_payment(db,o,p)
    db.add(LiveEvent(id=eid,event_type=kind))
    try:db.commit()
    except IntegrityError:
        db.rollback()
        if db.get(LiveEvent,eid):return {'received':True,'duplicate':True}
        raise HTTPException(503,'Payment event could not be persisted; retry')
    return {'received':True}

@app.post('/api/billing/live/webhook')
async def webhook(request:WebRequest,x_razorpay_signature:str=Header(default=''),x_razorpay_event_id:str=Header(default=''),db=Depends(db_session)):
    # Reconciliation continues when checkout switch is OFF, including refunds.
    if not configured():raise HTTPException(503,'Live webhook not configured')
    raw=await request.body()
    if len(raw)>256000:raise HTTPException(413,'Webhook too large')
    wanted=hmac.new(os.environ['RAZORPAY_LIVE_WEBHOOK_SECRET'].encode(),raw,hashlib.sha256).hexdigest()
    if not hmac.compare_digest(wanted,x_razorpay_signature):raise HTTPException(400,'Invalid webhook signature')
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,160}',x_razorpay_event_id):raise HTTPException(400,'Invalid event ID')
    try:event=json.loads(raw)
    except (ValueError,UnicodeError):raise HTTPException(400,'Invalid webhook')
    if not isinstance(event,dict):raise HTTPException(400,'Invalid webhook')
    return await run_in_threadpool(process_event,db,x_razorpay_event_id,event)

@app.get('/policies',response_class=HTMLResponse)
def policies():
    p=merchant();approved=flag('PAYMENT_POLICIES_APPROVED') and bool(p['name'] and p['email'] and p['address'])
    contact='<p>'+escape(p['name'])+'<br>'+escape(p['address'])+'<br>'+escape(p['email'])+'</p>' if approved else '<p>Commercial checkout is not open; merchant contact details await owner confirmation.</p>'
    return HTMLResponse('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mentrix | Payment and service policies</title><link rel="stylesheet" href="/static/style.css"><link rel="stylesheet" href="/static/studio.css?v=mentrix1"><body><main style="max-width:850px;margin:auto;padding:24px"><p><a href="/">← Mentrix</a></p><h1>Service, payment and privacy policies / सेवा, देयक व गोपनीयता धोरण</h1><p>Version '''+POLICY_VERSION+(' · owner-approved' if approved else ' · Draft for owner review; live checkout closed')+'''</p>
<h2>Service and delivery / सेवा व वितरण</h2><p>Mentrix (formerly SpardhaAI) is an independent MPSC preparation service, not affiliated with MPSC. Free study access remains available. Premium ₹149/month and Pro ₹299/month are recurring monthly subscriptions billed by Razorpay; prices shown at checkout are the amounts charged per billing cycle. Paid access starts after Razorpay confirms the first captured subscription charge. Availability depends on the reviewed question bank and selected exam. No examination outcome is guaranteed. The tutor may be limited by available sources.</p><p>Mentrix ही स्वतंत्र MPSC अभ्यास सेवा आहे; आयोगाशी संलग्न नाही. मोफत अभ्यास उपलब्ध राहतो. Premium ₹149/महिना व Pro ₹299/महिना ही Razorpay द्वारे मासिक आकारली जाणारी सदस्यत्वे आहेत. चेकआउटवरील किंमत प्रत्येक मासिक बिलिंग चक्रासाठी आहे. Razorpay कडून पहिले देयक पडताळल्यानंतर सशुल्क प्रवेश सुरू होतो. परीक्षेतील यशाची हमी नाही.</p>
<h2>Payment, renewal and cancellation / देयक, नूतनीकरण व रद्द करणे</h2><p>Live subscriptions use Razorpay hosted checkout. We do not collect card numbers, UPI PINs or banking credentials. When you subscribe, you authorize Razorpay to charge the selected plan monthly until you cancel or the subscription ends. You can request cancellation from Plan & Billing; cancellation is scheduled at the end of the current paid billing period, and no later renewal should be charged. Any authorization or first-cycle charge shown by Razorpay is presented before you confirm checkout.</p><p>प्रत्यक्ष सदस्यत्वासाठी Razorpay सुरक्षित चेकआउट वापरले जाते. कार्ड क्रमांक, UPI PIN किंवा बँक लॉगिन आम्ही घेत नाही. सदस्यत्व घेतल्यावर तुम्ही रद्द करेपर्यंत किंवा सदस्यत्व संपेपर्यंत निवडलेल्या योजनेचे मासिक शुल्क Razorpay द्वारे आकारण्यास संमती देता. Plan & Billing मधून रद्द करण्याची विनंती करता येते; चालू सशुल्क बिलिंग कालावधी संपल्यावर रद्द होईल आणि त्यानंतरचे नूतनीकरण शुल्क आकारले जाऊ नये.</p>
<h2>Refunds and payment support / परतावा व देयक मदत</h2><p>For duplicate charges, payment without delivered access, or other refund requests, contact the merchant support address below with the order ID and description; never send payment secrets. The merchant reviews requests and applicable rights, confirms the outcome and, if granted, initiates the refund through the original payment provider. Bank processing timing depends on the payment method. A confirmed full refund ends access for that order; partial refunds are shown in history. Nothing here limits applicable consumer rights.</p><p>दुबार शुल्क, पैसे भरूनही प्रवेश न मिळणे किंवा इतर परतावा विनंतीसाठी ऑर्डर क्रमांक व समस्या खालील संपर्कावर कळवा; गोपनीय देयक माहिती पाठवू नका. व्यापारी विनंती तपासून पात्र परतावा मूळ देयक माध्यमातून करेल. बँक प्रक्रियेचा कालावधी माध्यमानुसार बदलतो. पूर्ण परताव्यानंतर त्या ऑर्डरचा प्रवेश संपतो. लागू ग्राहक हक्क अबाधित आहेत.</p>
<h2>Privacy and accounts / गोपनीयता व खाते</h2><p>We store account information, learning progress, question attempts, payment order identifiers, entitlement dates and refund status to provide learning services, secure accounts and reconcile payments. Razorpay processes payment details under its own policies. Account export and closure are available in settings. Closure removes personal learning data and pseudonymizes the account; necessary payment records and backups may be retained for reconciliation, fraud prevention and applicable retention requirements. Contact the merchant for privacy or billing questions. Transactional email providers process your address and account links for verification or recovery. The default tutor uses local retrieval; only when you opt in may your study question and reviewed public excerpts be sent to a configured external AI provider, which may process data according to its own privacy terms. Do not include personal information or secrets in tutor prompts.</p><p>सेवा देण्यासाठी खाते माहिती, अभ्यास प्रगती, प्रश्न प्रयत्न, देयक ऑर्डर क्रमांक, प्रवेश कालावधी आणि परतावा स्थिती साठवली जाते. Razorpay स्वतःच्या धोरणानुसार देयक माहिती प्रक्रिया करते. सेटिंग्जमध्ये खाते निर्यात व बंद करण्याची सुविधा आहे. खाते बंद केल्यानंतर आवश्यक देयक नोंदी आणि बॅकअप संबंधित आवश्यकतांनुसार राखले जाऊ शकतात. ईमेल पडताळणी व खाते पुनर्प्राप्तीसाठी ईमेल सेवा वापरली जाते. शिक्षकाचा स्थानिक शोध डीफॉल्ट आहे; आपण परवानगी दिल्यासच अभ्यास प्रश्न व सार्वजनिक संदर्भ बाह्य AI सेवेकडे पाठवले जाऊ शकतात. वैयक्तिक किंवा गोपनीय माहिती देऊ नका.</p><h2>Merchant and support / व्यापारी व मदत</h2>'''+contact+'''</main></body></html>''')


@app.get('/api/admin/billing/live-orders')
def admin_orders(offset:int=0,limit:int=50,u=Depends(admin),db=Depends(db_session)):
    rows=db.query(LiveOrder).order_by(LiveOrder.created_at.desc(),LiveOrder.id).offset(max(0,offset)).limit(min(100,max(1,limit))).all()
    return [dict(order_public(o),user_id=o.user_id,policy_version=o.policy_version,accepted_at=iso(o.accepted_at)) for o in rows]

@app.get('/pricing',response_class=HTMLResponse)
def public_pricing():
    return HTMLResponse('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mentrix | Pricing</title><link rel="stylesheet" href="/static/style.css"><link rel="stylesheet" href="/static/studio.css?v=mentrix1"><body><main style="max-width:1000px;margin:auto;padding:24px"><p><a href="/">← Mentrix</a></p><h1>MPSC study plans / अभ्यास योजना</h1><p>Digital exam preparation in Marathi and English. Independent of MPSC. Live subscriptions require verified email and owner launch approval. Free study remains available.</p><div class="pricing"><div class="card"><h2>Free</h2><div class="price">₹0</div><p>Up to 20 questions per session, 2 mocks/day, 5 tutor prompts/day.</p></div><div class="card"><h2>Premium</h2><div class="price">₹149 <small>/ month</small></div><p>Up to 60 questions per session, 5 mocks/day, 30 tutor prompts/day.</p></div><div class="card"><h2>Pro</h2><div class="price">₹299 <small>/ month</small></div><p>Up to 100 questions per session, 15 mocks/day, 80 tutor prompts/day.</p></div></div><p>Paid plans renew monthly until cancelled. Cancel at the end of the current billing period. All figures are maximum usage allowances, not a promise that every exam has that many reviewed questions. Access is digital. <a href="/policies">Service, payment, refund and privacy policies / धोरणे</a></p><p><a href="/">Sign in or register / खाते तयार करा</a></p></main></body></html>''')
