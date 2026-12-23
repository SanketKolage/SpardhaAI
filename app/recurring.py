"""Razorpay TEST recurring entitlements. No access until a verified captured charge."""
import os,re,json,time,base64
from datetime import datetime,timezone
from urllib.request import Request,urlopen
from fastapi import Depends,HTTPException
from sqlalchemy import Column,String,Integer,DateTime,ForeignKey
from .main import ensure_schema
from .main import app,Base,engine,db_session,current_user,User,Subscription,PRICES,OrderInput
from .billing_ops import test_keys,fetch_payment
from .payment_config import test_checkout_configured

class RecurringAgreement(Base):
    __tablename__='recurring_agreements'
    id=Column(String(150),primary_key=True)
    user_id=Column(Integer,ForeignKey('users.id'),index=True,nullable=False)
    plan=Column(String(20),nullable=False)
    provider_plan=Column(String(150),nullable=False)
    status=Column(String(30),nullable=False)
    last_cycle_end=Column(DateTime)
    created_at=Column(DateTime,default=datetime.utcnow)

class RecurringCharge(Base):
    __tablename__='recurring_charges'
    payment_id=Column(String(150),primary_key=True)
    agreement_id=Column(String(150),ForeignKey('recurring_agreements.id'),nullable=False)
    cycle_end=Column(DateTime,nullable=False)

ensure_schema()
CLOSED=('cancelled','completed','expired')
def configured(plan):
    from .live_billing import mode
    if mode()=='live':return False
    return bool(test_checkout_configured(require_webhook=True) and re.fullmatch(r'plan_[A-Za-z0-9]+',os.getenv('RAZORPAY_'+plan.upper()+'_PLAN_ID','')))

def request_provider(path,payload=None):
    key,secret=test_keys()
    req=Request('https://api.razorpay.com/v1/'+path,data=json.dumps(payload).encode() if payload is not None else None,headers={'Authorization':'Basic '+base64.b64encode((key+':'+secret).encode()).decode(),'Content-Type':'application/json'})
    try:
        with urlopen(req,timeout=8) as resp:return json.load(resp)
    except Exception:raise HTTPException(502,'Test subscription provider unavailable')

@app.get('/api/billing/recurring')
def recurring_status(u=Depends(current_user),db=Depends(db_session)):
    from .live_billing import mode
    if mode()=='live':
        from .live_recurring import live_recurring_status
        return live_recurring_status(u,db)
    rows=db.query(RecurringAgreement).filter_by(user_id=u.id).order_by(RecurringAgreement.created_at.desc()).limit(10).all()
    return {'available':{p:configured(p) for p in PRICES},'agreements':[{'id':x.id,'plan':x.plan,'status':x.status,'expires_at':x.last_cycle_end.isoformat() if x.last_cycle_end else None} for x in rows],'mode':'test'}

@app.post('/api/billing/recurring')
def start_recurring(v:OrderInput,u=Depends(current_user),db=Depends(db_session)):
    if v.plan not in PRICES:raise HTTPException(422,'Invalid plan')
    from .live_billing import mode,has_live_history
    if mode()=='live' or has_live_history(db,u.id):raise HTTPException(403,'Live automatic renewal is not available')
    if not configured(v.plan):raise HTTPException(503,'Recurring TEST plan not configured')
    db.query(User).filter_by(id=u.id).with_for_update().one()
    old=db.query(RecurringAgreement).filter(RecurringAgreement.user_id==u.id,RecurringAgreement.status.not_in(CLOSED)).first()
    if old:raise HTTPException(409,'Cancel existing test recurring agreement first')
    sub=db.query(Subscription).filter_by(user_id=u.id).first()
    if sub and sub.status=='active' and sub.expires_at and sub.expires_at>datetime.utcnow():raise HTTPException(409,'Wait for current paid test access to expire before starting recurring billing')
    pid=os.environ['RAZORPAY_'+v.plan.upper()+'_PLAN_ID']
    plan=request_provider('plans/'+pid)
    if plan.get('id')!=pid or plan.get('period')!='monthly' or plan.get('interval')!=1 or plan.get('item',{}).get('amount')!=PRICES[v.plan] or plan.get('item',{}).get('currency')!='INR':raise HTTPException(409,'Configured plan does not match the advertised monthly price')
    data=request_provider('subscriptions',{'plan_id':pid,'total_count':12,'quantity':1,'customer_notify':True,'expire_by':int(time.time())+1800})
    sid=data.get('id','')
    if not re.fullmatch(r'sub_[A-Za-z0-9]+',sid) or data.get('plan_id')!=pid:raise HTTPException(502,'Unexpected provider subscription')
    db.add(RecurringAgreement(id=sid,user_id=u.id,plan=v.plan,provider_plan=pid,status='created'));db.commit()
    return {'subscription_id':sid,'key_id':test_keys()[0],'plan':v.plan,'mode':'test'}

@app.post('/api/billing/recurring/{sid}/cancel')
def cancel_recurring(sid:str,u=Depends(current_user),db=Depends(db_session)):
    a=db.query(RecurringAgreement).filter_by(id=sid,user_id=u.id).with_for_update().first()
    if not a:raise HTTPException(404,'Agreement missing')
    if a.status in CLOSED:return {'status':a.status}
    data=request_provider('subscriptions/'+a.id+'/cancel',{'cancel_at_cycle_end':False})
    if data.get('id')!=a.id or data.get('status')!='cancelled':raise HTTPException(502,'Cancellation not confirmed')
    a.status='cancelled';db.commit()
    return {'status':'cancelled','notice':'Renewals stopped; previously paid access lasts until expiry.'}

def reconcile_recurring(db,event):
    name=event.get('event')
    entity=event.get('payload',{}).get('subscription',{}).get('entity',{})
    sid=entity.get('id','')
    if not re.fullmatch(r'sub_[A-Za-z0-9]+',sid):raise HTTPException(400,'Invalid subscription event')
    a=db.query(RecurringAgreement).filter_by(id=sid).with_for_update().first()
    if not a:return False
    # Signed events can arrive out of order; verify current provider state.
    actual=request_provider('subscriptions/'+sid)
    if actual.get('id')!=sid or actual.get('plan_id')!=a.provider_plan:raise HTTPException(400,'Subscription mismatch')
    status=actual.get('status','')
    if status not in ('created','authenticated','active','pending','halted','paused','cancelled','completed','expired'):raise HTTPException(409,'Unexpected subscription status')
    a.status=status
    if name!='subscription.charged':return True
    p=event.get('payload',{}).get('payment',{}).get('entity',{})
    pid=p.get('id','')
    if not re.fullmatch(r'pay_[A-Za-z0-9]+',pid):raise HTTPException(400,'Invalid recurring charge')
    if db.get(RecurringCharge,pid):return True
    payment=fetch_payment(pid)
    if payment.get('id')!=pid or payment.get('status')!='captured' or payment.get('amount')!=PRICES[a.plan] or payment.get('currency')!='INR':raise HTTPException(409,'Recurring charge unconfirmed')
    # Signed event supplies the specific cycle, never extend from a later fetched cycle.
    end=entity.get('current_end')
    if not isinstance(end,int) or end<=0 or end>int(time.time())+62*86400:raise HTTPException(400,'Invalid cycle end')
    expires=datetime.fromtimestamp(end,timezone.utc).replace(tzinfo=None)
    db.add(RecurringCharge(payment_id=pid,agreement_id=sid,cycle_end=expires))
    if a.last_cycle_end and expires<=a.last_cycle_end:return True
    a.last_cycle_end=expires
    sub=db.query(Subscription).filter_by(user_id=a.user_id).with_for_update().first()
    if not sub:raise HTTPException(409,'Account entitlement missing')
    # Do not overwrite a newer paid entitlement with delayed old events.
    from .privacy import ClosedAccount
    if not db.get(ClosedAccount,a.user_id) and expires>datetime.utcnow() and (not sub.expires_at or expires>sub.expires_at):
        sub.plan=a.plan;sub.status='active';sub.expires_at=expires;sub.razorpay_order_id=None;sub.razorpay_payment_id=pid
    return True
