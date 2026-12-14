"""Signed test-mode payment recovery, idempotent on payment order and event ID."""
import os, json, re, hmac, hashlib, base64
from datetime import datetime
from pydantic import BaseModel,Field
from urllib.request import Request as HTTPRequest, urlopen
from fastapi import Depends, HTTPException, Header, Request
from sqlalchemy import Column, String, DateTime
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool
from .main import ensure_schema
from .payment_config import test_credentials,is_test_key
from .main import app, Base, engine, db_session, PaymentOrder, Subscription, Audit, current_user, grant_payment

class PaymentEvent(Base):
    __tablename__='payment_events'
    event_id=Column(String(160),primary_key=True)
    event_type=Column(String(80),nullable=False)
    processed_at=Column(DateTime,default=datetime.utcnow,nullable=False)

ensure_schema()

def test_keys():
    key,secret,_=test_credentials()
    if not is_test_key(key) or not secret:raise HTTPException(503,'Test payment provider unavailable')
    return key,secret

def fetch_payment(payment_id):
    key,secret=test_keys()
    req=HTTPRequest('https://api.razorpay.com/v1/payments/'+payment_id,headers={'Authorization':'Basic '+base64.b64encode((key+':'+secret).encode()).decode()})
    try:
        with urlopen(req,timeout=4) as response:return json.load(response)
    except Exception:raise HTTPException(502,'Unable to reconcile test payment')

def fetch_order_payments(order_id):
    key,secret=test_keys()
    req=HTTPRequest('https://api.razorpay.com/v1/orders/'+order_id+'/payments',
        headers={'Authorization':'Basic '+base64.b64encode((key+':'+secret).encode()).decode()})
    try:
        with urlopen(req,timeout=4) as response:data=json.load(response)
        if not isinstance(data,dict) or not isinstance(data.get('items'),list):raise ValueError()
        return data['items']
    except Exception:raise HTTPException(502,'Unable to reconcile test order')

REFUND_ACTION='test_payment_refund_confirmed'

def refund_recorded(db,order):
    return db.query(Audit.id).filter_by(actor_id=order.user_id,action=REFUND_ACTION,details=order.id).first() is not None

def record_full_refund(db,order,pid):
    # Never revoke a different order or grant access on a refund-before-capture.
    if order.payment_id and order.payment_id!=pid:raise HTTPException(409,'Payment belongs to a different order')
    other=db.query(PaymentOrder).filter(PaymentOrder.payment_id==pid,PaymentOrder.id!=order.id).first()
    if other:raise HTTPException(409,'Payment already linked to another order')
    order.payment_id=pid
    if not refund_recorded(db,order):
        db.add(Audit(actor_id=order.user_id,action=REFUND_ACTION,details=order.id))
    sub=db.query(Subscription).filter_by(user_id=order.user_id).with_for_update().first()
    if sub and sub.razorpay_payment_id==pid:
        sub.status='refunded';sub.expires_at=datetime.utcnow()

def apply_test_payment(db,order,data):
    if not isinstance(data,dict) or data.get('order_id')!=order.id or data.get('currency')!='INR' or data.get('amount')!=order.amount:
        raise HTTPException(400,'Inconsistent test payment')
    pid=data.get('id')
    if not isinstance(pid,str) or not re.fullmatch(r'pay_[A-Za-z0-9]+',pid):raise HTTPException(400,'Invalid test payment')
    refunded=data.get('amount_refunded',0)
    if type(refunded) is not int or not 0<=refunded<=order.amount:raise HTTPException(400,'Invalid test refund amount')
    if data.get('status')=='refunded' and refunded!=order.amount:raise HTTPException(409,'Refund not yet confirmed')
    if data.get('status') not in ('captured','refunded'):raise HTTPException(409,'Payment not captured')
    if refunded==order.amount:
        record_full_refund(db,order,pid)
        return 'refunded'
    if refund_recorded(db,order):
        return 'refunded'
    grant_payment(db,order,pid)
    return 'partially_refunded' if refunded else 'captured'

class TestReconcile(BaseModel):
    order_id:str=Field(pattern=r'^order_[A-Za-z0-9]+$',max_length=150)

@app.post('/api/billing/test/reconcile')
def reconcile_test(v:TestReconcile,u=Depends(current_user),db=Depends(db_session)):
    # Provider test credentials only, no refund initiation or new charges.
    test_keys()
    order=db.query(PaymentOrder).filter_by(id=v.order_id,user_id=u.id).with_for_update().first()
    if not order:raise HTTPException(404,'Test order not found')
    if order.payment_id:
        pid=order.payment_id
        payment=fetch_payment(pid)
    else:
        items=fetch_order_payments(order.id)
        candidates=[p for p in items if isinstance(p,dict) and p.get('order_id')==order.id and p.get('status') in ('captured','refunded')]
        if not candidates:return {'state':'pending','mode':'test'}
        if len(candidates)!=1:raise HTTPException(409,'Multiple captured payments: owner review required')
        pid=candidates[0].get('id')
        if not isinstance(pid,str) or not re.fullmatch(r'pay_[A-Za-z0-9]+',pid):raise HTTPException(400,'Invalid test payment')
        payment=fetch_payment(pid)
    if not isinstance(payment,dict) or payment.get('id')!=pid:raise HTTPException(400,'Inconsistent test payment identity')
    state=apply_test_payment(db,order,payment)
    db.commit()
    return {'state':state,'mode':'test'}

def reconcile(db,event_id,event):
    if db.get(PaymentEvent,event_id):return {'received':True,'duplicate':True}
    name=event.get('event','')
    if isinstance(name,str) and name.startswith('subscription.'):
        from .recurring import reconcile_recurring
        if name not in ('subscription.charged','subscription.activated','subscription.authenticated','subscription.cancelled','subscription.completed','subscription.halted','subscription.pending','subscription.paused','subscription.resumed'):return {'received':True,'ignored':True}
        changed=reconcile_recurring(db,event)
        if not changed:return {'received':True,'ignored':True}
        db.add(PaymentEvent(event_id=event_id,event_type=name));db.commit()
        return {'received':True}
    if name not in ('payment.captured','refund.processed'):return {'received':True,'ignored':True}
    p=event.get('payload',{}).get('payment',{}).get('entity',{})
    refund=event.get('payload',{}).get('refund',{}).get('entity',{})
    pid=p.get('id') if name=='payment.captured' else refund.get('payment_id')
    if not isinstance(pid,str) or not re.fullmatch(r'pay_[A-Za-z0-9]+',pid):raise HTTPException(400,'Invalid payment event')
    data=fetch_payment(pid)
    if data.get('id')!=pid or data.get('currency')!='INR':raise HTTPException(400,'Inconsistent test payment')
    order=db.query(PaymentOrder).filter_by(id=data.get('order_id')).with_for_update().first()
    if not order:
        if name=='refund.processed':
            from .recurring import RecurringCharge,RecurringAgreement
            charge=db.get(RecurringCharge,pid)
            if charge and data.get('amount_refunded',0)>=data.get('amount',1):
                agreement=db.get(RecurringAgreement,charge.agreement_id)
                sub=db.query(Subscription).filter_by(user_id=agreement.user_id).with_for_update().first()
                if sub and sub.razorpay_payment_id==pid:sub.status='refunded';sub.expires_at=datetime.utcnow()
                db.add(PaymentEvent(event_id=event_id,event_type=name));db.commit()
                return {'received':True}
        return {'received':True,'ignored':True}
    if name=='refund.processed' and (type(data.get('amount_refunded')) is not int or data['amount_refunded']<=0):
        raise HTTPException(409,'Refund not yet confirmed by provider')
    apply_test_payment(db,order,data)
    db.add(PaymentEvent(event_id=event_id,event_type=name))
    try:db.commit()
    except IntegrityError:db.rollback()
    return {'received':True}

@app.post('/api/billing/webhook')
async def webhook(request:Request,x_razorpay_signature:str=Header(default=''),x_razorpay_event_id:str=Header(default=''),db=Depends(db_session)):
    test_keys()
    _,_,secret=test_credentials()
    if not secret:raise HTTPException(503,'Test webhook is not configured')
    raw=await request.body()
    wanted=hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest()
    if not hmac.compare_digest(wanted,x_razorpay_signature):raise HTTPException(400,'Invalid webhook signature')
    if not x_razorpay_event_id or len(x_razorpay_event_id)>160:raise HTTPException(400,'Missing event identifier')
    try:event=json.loads(raw)
    except (ValueError,UnicodeError):raise HTTPException(400,'Invalid event')
    if not isinstance(event,dict):raise HTTPException(400,'Invalid event')
    return await run_in_threadpool(reconcile,db,x_razorpay_event_id,event)

@app.get('/api/billing/history')
def history(u=Depends(current_user),db=Depends(db_session)):
    from .live_billing import live_history
    refunded={x[0] for x in db.query(Audit.details).filter_by(actor_id=u.id,action=REFUND_ACTION)}
    return live_history(db,u.id)+[{'order_id':o.id,'plan':o.plan,'amount':o.amount,'paid':bool(o.payment_id) and o.id not in refunded,
        'state':'refunded' if o.id in refunded else 'captured' if o.payment_id else 'pending',
        'created_at':o.created_at.isoformat(),'expires_at':o.expires_at.isoformat() if o.expires_at else None,'mode':'test'}
        for o in db.query(PaymentOrder).filter_by(user_id=u.id).order_by(PaymentOrder.created_at.desc()).limit(50)]
