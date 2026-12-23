"""Authenticated data access and pseudonymous account closure."""
import json,hmac,secrets
from datetime import datetime
from fastapi import Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import Column,Integer,DateTime,ForeignKey
from .main import ensure_schema
from .main import app,Base,engine,User,Attempt,PracticeSubmission,PlanTask,Audit,Subscription,PaymentOrder,db_session,current_user,encode_pw
from .features import MockSession,MockAnswer
from .accounts import AccountVerification,Challenge
from .recurring import RecurringAgreement,CLOSED,RecurringCharge

class ClosedAccount(Base):
    __tablename__='closed_accounts'
    user_id=Column(Integer,ForeignKey('users.id'),primary_key=True)
    closed_at=Column(DateTime,default=datetime.utcnow,nullable=False)
ensure_schema()

class Reauth(BaseModel):
    password:str=Field(min_length=1,max_length=128)
class CloseRequest(Reauth):
    confirmation:str=Field(max_length=12)

def authenticate(db,user,password):
    u=db.query(User).filter_by(id=user.id).with_for_update().one()
    if db.get(ClosedAccount,u.id) or not hmac.compare_digest(u.pw_hash,encode_pw(password,u.salt)):raise HTTPException(401,'Current password is incorrect')
    return u

def iso(d):return d.isoformat()+'Z' if d else None
def page(q,offset,limit):return q.offset(offset).limit(limit+1).all()
def response_page(rows,limit,serialize):
    return {'items':[serialize(r) for r in rows[:limit]],'more':len(rows)>limit}

@app.post('/api/account/export')
def export_account(v:Reauth,offset:int=0,limit:int=500,u=Depends(current_user),db=Depends(db_session)):
    u=authenticate(db,u,v.password);offset=max(0,offset);limit=min(500,max(1,limit))
    from .live_billing import LiveOrder,order_public,mode,active_order
    from .live_recurring import LiveAgreement,LiveCharge
    sub=db.query(Subscription).filter_by(user_id=u.id).first()
    live=active_order(db,u.id)
    result={'profile':{'name':u.name,'email':u.email,'created_at':iso(u.created_at),'email_verified':bool(db.get(AccountVerification,u.id))},
            'subscription':{'plan':sub.plan,'status':sub.status,'expires_at':iso(sub.expires_at)} if sub else None,
            'live_subscription':order_public(live) if live else None,'mode':mode(),'offset':offset,'limit':limit}
    specs={
      'attempts':(db.query(Attempt).filter_by(user_id=u.id).order_by(Attempt.id),lambda x:{'question_id':x.question_id,'selected':x.selected,'correct':x.correct,'created_at':iso(x.created_at)}),
      'planner':(db.query(PlanTask).filter_by(user_id=u.id).order_by(PlanTask.id),lambda x:{'title':x.title,'minutes':x.minutes,'done':x.done,'created_at':iso(x.created_at)}),
      'mocks':(db.query(MockSession).filter_by(user_id=u.id).order_by(MockSession.id),lambda x:{'id':x.id,'exam':x.exam,'started':iso(x.started),'submitted':iso(x.submitted),'result':{k:v for k,v in json.loads(x.result or '{}').items() if k in ('score','correct','answered','total','expired','accuracy')}}),
      'mock_answers':(db.query(MockAnswer).join(MockSession,MockSession.id==MockAnswer.mock_id).filter(MockSession.user_id==u.id).order_by(MockAnswer.id),lambda x:{'mock_id':x.mock_id,'question_id':x.question_id,'selected':x.selected}),
      'live_orders':(db.query(LiveOrder).filter_by(user_id=u.id).order_by(LiveOrder.created_at,LiveOrder.id),order_public),
      'live_agreements':(db.query(LiveAgreement).filter_by(user_id=u.id).order_by(LiveAgreement.created_at,LiveAgreement.id),lambda x:{'plan':x.plan,'status':x.status,'cancel_at_period_end':x.cancel_at_period_end,'last_cycle_end':iso(x.last_cycle_end)}),
      'live_subscription_charges':(db.query(LiveCharge).join(LiveAgreement,LiveAgreement.id==LiveCharge.agreement_id).filter(LiveAgreement.user_id==u.id).order_by(LiveCharge.created_at,LiveCharge.payment_id),lambda x:{'amount':x.amount,'cycle_end':iso(x.cycle_end),'created_at':iso(x.created_at)}),
      'test_orders':(db.query(PaymentOrder).filter_by(user_id=u.id).order_by(PaymentOrder.created_at,PaymentOrder.id),lambda x:{'plan':x.plan,'amount':x.amount,'paid':bool(x.payment_id),'created_at':iso(x.created_at),'expires_at':iso(x.expires_at)}),
      'test_agreements':(db.query(RecurringAgreement).filter_by(user_id=u.id).order_by(RecurringAgreement.id),lambda x:{'plan':x.plan,'status':x.status,'last_cycle_end':iso(x.last_cycle_end)}),
    }
    for key,(query,serializer) in specs.items():result[key]=response_page(page(query,offset,limit),limit,serializer)
    result['more']=any(result[k]['more'] for k in specs)
    return result

@app.post('/api/account/close')
def close_account(v:CloseRequest,u=Depends(current_user),db=Depends(db_session)):
    if v.confirmation!='CLOSE':raise HTTPException(422,'Type CLOSE to confirm account closure')
    u=authenticate(db,u,v.password)
    if u.is_admin:raise HTTPException(409,'Owner/admin accounts require an independently authorized administrator transfer')
    from .live_recurring import cancel_open_agreements
    cancel_open_agreements(db,u.id)
    if db.query(RecurringAgreement).filter(RecurringAgreement.user_id==u.id,RecurringAgreement.status.notin_(CLOSED)).first():raise HTTPException(409,'Cancel the test renewal agreement before closing your account')
    # Retain pseudonymous payment ledgers and system audit records.
    ids=db.query(MockSession.id).filter_by(user_id=u.id)
    db.query(MockAnswer).filter(MockAnswer.mock_id.in_(ids)).delete(synchronize_session=False)
    db.query(MockSession).filter_by(user_id=u.id).delete(synchronize_session=False)
    db.query(PracticeSubmission).filter_by(user_id=u.id).delete(synchronize_session=False)
    db.query(Attempt).filter_by(user_id=u.id).delete(synchronize_session=False)
    db.query(PlanTask).filter_by(user_id=u.id).delete(synchronize_session=False)
    db.query(Challenge).filter_by(user_id=u.id).delete(synchronize_session=False)
    db.query(AccountVerification).filter_by(user_id=u.id).delete(synchronize_session=False)
    db.query(Audit).filter(Audit.actor_id==u.id,Audit.action!='test_payment_refund_confirmed').delete(synchronize_session=False)
    sub=db.query(Subscription).filter_by(user_id=u.id).first()
    if sub:sub.plan='free';sub.status='closed';sub.expires_at=None
    u.email='closed-'+secrets.token_hex(24)+'@invalid.example';u.name='Closed account';u.salt=secrets.token_hex(16);u.pw_hash=encode_pw(secrets.token_urlsafe(48),u.salt)
    db.add(ClosedAccount(user_id=u.id));db.add(Audit(actor_id=u.id,action='account_closed',details='personal learning data removed; pseudonymous payment ledger retained'));db.commit()
    return {'closed':True,'notice':'Learning data removed; pseudonymous payment ledger retained. Backups expire under the owner infrastructure retention policy.'}
