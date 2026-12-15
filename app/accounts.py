"""Account recovery, verification and revocable session lifecycle. Secrets never returned."""
import os, smtplib, ssl, hashlib, hmac, secrets, json, re
from urllib.request import Request,urlopen
from urllib.error import HTTPError, URLError
from email.message import EmailMessage
from email.utils import parseaddr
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

def mail_provider():
    # Prefer an explicitly configured provider; never silently fail over with
    # account verification links to a different provider.
    choice=os.getenv('MAIL_PROVIDER','').strip().lower()
    if not choice:
        choice='resend' if os.getenv('RESEND_API_KEY') else 'brevo' if os.getenv('BREVO_API_KEY') else 'smtp'
    if choice=='resend' and os.getenv('RESEND_API_KEY'):return choice
    if choice=='brevo' and os.getenv('BREVO_API_KEY'):return choice
    if choice=='smtp' and os.getenv('SMTP_HOST') and os.getenv('RENDER')!='true':return choice
    return None

def mail_ready():
    try:
        url=urlsplit(os.getenv('APP_PUBLIC_URL',''))
        sender=os.getenv('SMTP_FROM','')
        _,address=parseaddr(sender)
        return bool(mail_provider() and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',address) and not any(c in sender for c in '\r\n') and
                    url.scheme=='https' and url.netloc and not url.username and not url.password and not url.query and not url.fragment)
    except (ValueError,TypeError):return False

_mail_diagnostic = {'category':'not_attempted_since_restart','http_status':None,'provider':None,'time':None}

def mail_diagnostic():
    # Process-local, aggregate only; never return a recipient, challenge, key or provider error body.
    return dict(_mail_diagnostic)

def record_mail_diagnostic(category, status=None):
    global _mail_diagnostic
    _mail_diagnostic = {'category':category,'http_status':status,'provider':mail_provider(),
                        'time':datetime.now(timezone.utc).isoformat()}
    print('Account mail diagnostic: '+json.dumps(_mail_diagnostic),flush=True)

def classify_mail_error(exc):
    if isinstance(exc, HTTPError):
        status=exc.code
        # Inspect a bounded provider error privately and map it to fixed categories.
        # The error text is never returned or logged, even if it contains private data.
        try:
            body=exc.read(4096).decode('utf-8','replace').lower()
        except Exception:
            body=''
        if status in (400,401,403) and ('ip address' in body or 'ip-address' in body) and any(x in body for x in ('authoriz','allowlist','whitelist','blocked','unknown')):
            return 'provider_ip_rejected',status
        if status in (400,403) and ('sender' in body or 'domain' in body):
            return 'sender_or_domain_rejected',status
        if status==401:return 'provider_authentication_rejected',status
        if status==403:return 'provider_permission_rejected',status
        if status==429:return 'provider_rate_limited',status
        if status>=500:return 'provider_unavailable',status
        if status==400:return 'provider_request_rejected',status
        return 'provider_http_error',status
    if isinstance(exc, (TimeoutError,URLError,ConnectionError)):return 'provider_network_error',None
    return 'provider_or_application_error',None

def reserve_mail_quota():
    # Independent transaction BEFORE holding the challenge/user write lock,
    # including SQLite, which cannot support two simultaneous writers.
    from .rate_limit import allow
    return bool(mail_ready() and allow('transactional_email_daily',mail_provider(),80,86400))

def send_mail(email, purpose, code):
    provider=mail_provider()
    if not mail_ready():raise RuntimeError('Mail service not configured')
    url=os.environ['APP_PUBLIC_URL'].rstrip('/')+'/#'+('verify-email' if purpose=='verify' else 'reset-password')+'='+code
    msg=EmailMessage();msg['From']=os.environ['SMTP_FROM'];msg['To']=email;msg['Subject']='SpardhaAI account verification' if purpose=='verify' else 'SpardhaAI password reset'
    msg.set_content('Open this secure link within 30 minutes:\n'+url+'\nIf you did not request this, ignore the email.')
    if provider=='resend':
        req=Request('https://api.resend.com/emails',data=json.dumps({'from':os.environ['SMTP_FROM'],'to':[email],'subject':str(msg['Subject']),'text':msg.get_content()}).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+os.environ['RESEND_API_KEY']},method='POST')
        with urlopen(req,timeout=10) as response:json.load(response)
        return
    if provider=='brevo':
        name,address=parseaddr(os.environ['SMTP_FROM'])
        payload={'sender':{'name':name or 'SpardhaAI','email':address},'to':[{'email':email}],
            'subject':str(msg['Subject']),'textContent':msg.get_content()}
        req=Request('https://api.brevo.com/v3/smtp/email',data=json.dumps(payload).encode(),
            headers={'Content-Type':'application/json','api-key':os.environ['BREVO_API_KEY']},method='POST')
        with urlopen(req,timeout=10) as response:
            data=json.load(response)
            if not data.get('messageId'):raise ValueError('Email provider did not acknowledge delivery request')
        return
    with smtplib.SMTP(os.environ['SMTP_HOST'],int(os.getenv('SMTP_PORT','587')),timeout=10) as mail:
        mail.starttls(context=ssl.create_default_context())
        if os.getenv('SMTP_USERNAME'):mail.login(os.environ['SMTP_USERNAME'],os.environ['SMTP_PASSWORD'])
        mail.send_message(msg)

def digest(value):return hashlib.sha256(value.encode()).hexdigest()

def issue(db,u,purpose):
    try:
        if not reserve_mail_quota():
            record_mail_diagnostic('application_daily_quota_or_configuration');return 'unavailable'
    except Exception:
        record_mail_diagnostic('application_quota_database_error');return 'unavailable'
    now=datetime.utcnow()
    # User lock serializes challenge generation even across workers.
    db.query(User).filter_by(id=u.id).with_for_update().one()
    previous=db.query(Challenge).filter(Challenge.user_id==u.id,Challenge.purpose==purpose,Challenge.created_at>now-timedelta(minutes=2)).first()
    if previous:return 'cooldown'
    db.query(Challenge).filter(Challenge.user_id==u.id,Challenge.purpose==purpose,Challenge.consumed_at.is_(None)).update({'consumed_at':now})
    code=secrets.token_urlsafe(40)
    db.add(Challenge(digest=digest(code),user_id=u.id,purpose=purpose,expires_at=now+timedelta(minutes=30)))
    try:send_mail(u.email,purpose,code)
    except Exception as exc:
        db.rollback()
        # Never disclose address existence through a provider error.
        category,status=classify_mail_error(exc);record_mail_diagnostic(category,status)
        return 'unavailable'
    db.commit();record_mail_diagnostic('provider_accepted');return 'queued'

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
    if not db.get(AccountVerification,u.id):
        if issue(db,u,'verify')=='unavailable':raise HTTPException(503,'Email delivery temporarily unavailable. Try again later.')
    return {'requested':True}

@app.post('/api/auth/email/verify')
def verify(v:Code,db=Depends(db_session)):
    u=consume(db,v.code,'verify')
    if not db.get(AccountVerification,u.id):db.add(AccountVerification(user_id=u.id,verified_at=datetime.utcnow()))
    db.add(Audit(actor_id=u.id,action='email_verified',details=''));db.commit()
    return {'verified':True}
