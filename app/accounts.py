"""Account recovery, verification and revocable session lifecycle. Secrets never returned."""
import os, smtplib, ssl, hashlib, hmac, secrets, json
from urllib.request import Request,urlopen
from email.message import EmailMessage
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from fastapi import Depends, HTTPException, Header
from pydantic import BaseModel, Field
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey
from .main import ensure_schema
from .main import app, Base, engine, User, Audit, RevokedSession, db_session, current_user, claims, encode_pw, token

class AccountVerification(Base):
    __tablename__='account_verifications'
    user_id=Column(Integer,ForeignKey('users.id'),primary_key=True)
    verified_at=Column(DateTime,nullable=False)

class Challenge(Base):
    __tablename__='account_challenges'
    digest=Column(String(64),primary_key=True)
    user_id=Column(Integer,ForeignKey('users.id'),index=True,nullable=False)
    purpose=Column(String(20),nullable=False)
    created_at=Column(DateTime,default=datetime.utcnow,nullable=False)
    expires_at=Column(DateTime,nullable=False)
    consumed_at=Column(DateTime)

ensure_schema()

def mail_ready():
    url=urlsplit(os.getenv('APP_PUBLIC_URL',''))
    return bool((os.getenv('RESEND_API_KEY') or (os.getenv('SMTP_HOST') and os.getenv('RENDER')!='true')) and os.getenv('SMTP_FROM') and url.scheme=='https' and url.netloc and not url.username and not url.password)

def send_mail(email, purpose, code):
    url=os.environ['APP_PUBLIC_URL'].rstrip('/')+'/#'+('verify-email' if purpose=='verify' else 'reset-password')+'='+code
    msg=EmailMessage();msg['From']=os.environ['SMTP_FROM'];msg['To']=email;msg['Subject']='SpardhaAI account verification' if purpose=='verify' else 'SpardhaAI password reset'
    msg.set_content('Open this secure link within 30 minutes:\n'+url+'\nIf you did not request this, ignore the email.')
    if os.getenv('RESEND_API_KEY'):
        req=Request('https://api.resend.com/emails',data=json.dumps({'from':os.environ['SMTP_FROM'],'to':[email],'subject':str(msg['Subject']),'text':msg.get_content()}).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+os.environ['RESEND_API_KEY']},method='POST')
        with urlopen(req,timeout=10) as response:json.load(response)
        return
    with smtplib.SMTP(os.environ['SMTP_HOST'],int(os.getenv('SMTP_PORT','587')),timeout=10) as mail:
        mail.starttls(context=ssl.create_default_context())
        if os.getenv('SMTP_USERNAME'):mail.login(os.environ['SMTP_USERNAME'],os.environ['SMTP_PASSWORD'])
        mail.send_message(msg)

def digest(value):return hashlib.sha256(value.encode()).hexdigest()

def issue(db,u,purpose):
    now=datetime.utcnow()
    # User lock serializes challenge generation even across workers.
    db.query(User).filter_by(id=u.id).with_for_update().one()
    previous=db.query(Challenge).filter(Challenge.user_id==u.id,Challenge.purpose==purpose,Challenge.created_at>now-timedelta(minutes=2)).first()
    if previous:return
    db.query(Challenge).filter(Challenge.user_id==u.id,Challenge.purpose==purpose,Challenge.consumed_at.is_(None)).update({'consumed_at':now})
    code=secrets.token_urlsafe(40)
    db.add(Challenge(digest=digest(code),user_id=u.id,purpose=purpose,expires_at=now+timedelta(minutes=30)))
    try:send_mail(u.email,purpose,code)
    except Exception:
        db.rollback()
        # Never disclose address existence through a provider error.
        print('Account mail delivery unavailable')
        return
    db.commit()

def consume(db,code,purpose):
    c=db.query(Challenge).filter_by(digest=digest(code),purpose=purpose).first()
    if not c:raise HTTPException(400,'Invalid or expired link')
    u=db.query(User).filter_by(id=c.user_id).with_for_update().one()
    db.refresh(c,with_for_update=True)
    if c.consumed_at or c.expires_at<=datetime.utcnow():raise HTTPException(400,'Invalid or expired link')
    c.consumed_at=datetime.utcnow()
    return u

def rotate(u,password):
    u.salt=secrets.token_hex(16);u.pw_hash=encode_pw(password,u.salt)

class EmailRequest(BaseModel):email:str=Field(max_length=254)
class Code(BaseModel):code:str=Field(min_length=32,max_length=128)
class PasswordReset(Code):password:str=Field(min_length=10,max_length=128)
class PasswordChange(BaseModel):
    current_password:str=Field(max_length=128)
    password:str=Field(min_length=10,max_length=128)

@app.get('/api/account/status')
def status(u=Depends(current_user),db=Depends(db_session)):
    return {'email_verified':bool(db.get(AccountVerification,u.id)),'email_service_available':mail_ready()}

@app.post('/api/auth/logout')
def logout(authorization:str=Header(...),u=Depends(current_user),db=Depends(db_session)):
    c=claims(authorization)
    db.query(RevokedSession).filter(RevokedSession.expires_at<datetime.utcnow()).delete()
    db.add(RevokedSession(jti=c['jti'],expires_at=datetime.fromtimestamp(c['exp'],timezone.utc).replace(tzinfo=None)));db.commit()
    return {'signed_out':True}

@app.post('/api/auth/password/change')
def change(v:PasswordChange,u=Depends(current_user),db=Depends(db_session)):
    u=db.query(User).filter_by(id=u.id).with_for_update().one()
    if not hmac.compare_digest(u.pw_hash,encode_pw(v.current_password,u.salt)):raise HTTPException(400,'Current password is incorrect')
    rotate(u,v.password)
    db.query(Challenge).filter(Challenge.user_id==u.id,Challenge.purpose=='reset',Challenge.consumed_at.is_(None)).update({'consumed_at':datetime.utcnow()})
    db.add(Audit(actor_id=u.id,action='password_changed',details=''));db.commit()
    return {'token':token(u)}

@app.post('/api/auth/password/forgot')
def forgot(v:EmailRequest,db=Depends(db_session)):
    if not mail_ready():raise HTTPException(503,'Email recovery is not configured')
    u=db.query(User).filter_by(email=v.email.strip().lower()).first()
    if u:issue(db,u,'reset')
    return {'message':'If the account exists, a recovery link will be sent.'}

@app.post('/api/auth/password/reset')
def reset(v:PasswordReset,db=Depends(db_session)):
    u=consume(db,v.code,'reset');rotate(u,v.password)
    db.query(Challenge).filter(Challenge.user_id==u.id,Challenge.purpose=='reset',Challenge.consumed_at.is_(None)).update({'consumed_at':datetime.utcnow()})
    db.add(Audit(actor_id=u.id,action='password_reset',details=''));db.commit()
    return {'reset':True}

@app.post('/api/auth/email/request')
def request_verify(u=Depends(current_user),db=Depends(db_session)):
    if not mail_ready():raise HTTPException(503,'Email verification is not configured')
    if not db.get(AccountVerification,u.id):issue(db,u,'verify')
    return {'requested':True}

@app.post('/api/auth/email/verify')
def verify(v:Code,db=Depends(db_session)):
    u=consume(db,v.code,'verify')
    if not db.get(AccountVerification,u.id):db.add(AccountVerification(user_id=u.id,verified_at=datetime.utcnow()))
    db.add(Audit(actor_id=u.id,action='email_verified',details=''));db.commit()
    return {'verified':True}
