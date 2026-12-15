"""Owner-visible operational checks, without exposing secret configuration."""
import os
from datetime import datetime,timedelta
from sqlalchemy import inspect, text
from fastapi import Depends,HTTPException
from .main import app,Base,engine,admin,db_session,User,Audit,Question,Subscription
from .official_feeds import FeedState,OfficialItem
from .accounts import mail_ready,mail_provider,mail_diagnostic
from .rate_limit import RequestWindow
from .free_ai import status as free_status, diagnostic_status, provider_probe, capacity_status

def schema_status():
    i=inspect(engine)
    existing=set(i.get_table_names())
    missing=[]
    for table in Base.metadata.sorted_tables:
        if table.name not in existing:missing.append(table.name);continue
        present={c['name'] for c in i.get_columns(table.name)}
        missing.extend(f'{table.name}.{c.name}' for c in table.columns if c.name not in present)
    return {'ok':not missing,'missing':missing}

@app.get('/api/admin/operations')
def operations(u=Depends(admin),db=Depends(db_session)):
    from .live_billing import gates
    billing=gates(db)
    now=datetime.utcnow()
    feeds=[]
    for name in ('pib','mpsc'):
        s=db.get(FeedState,name)
        feeds.append({'name':name,'items':db.query(OfficialItem).filter_by(feed=name).count(),'last_success':s.success.isoformat()+'Z' if s and s.success else None,'stale':not s or not s.success or s.success<now-timedelta(hours=12),'error':bool(s and s.error)})
    return {'schema':schema_status(),'database':engine.dialect.name,'students':db.query(User).filter_by(is_admin=False).count(),'administrators':db.query(User).filter_by(is_admin=True).count(),
            'reviewed_questions':db.query(Question).filter_by(reviewed=True).count(),'active_test_entitlements':db.query(Subscription).filter(Subscription.status=='active',Subscription.expires_at>now).count(),
            'ai_diagnostics':diagnostic_status(),'free_ai_config':free_status(),'free_ai_capacity':capacity_status(db),'mail_diagnostic':mail_diagnostic(),'email_configured':mail_ready(),'email_provider':mail_provider() if mail_ready() else None,'verified_email_required':os.getenv('REQUIRE_VERIFIED_EMAIL','').lower()=='true','rate_limit_shared':True,'payment_mode':billing['mode'],'live_billing_ready':billing['ready'],'feeds':feeds,
            'backup_status':'Owner-controlled infrastructure backup/restore confirmation required'}

@app.post('/api/admin/operations/ai-probe/{provider}')
def ai_probe(provider:str,u=Depends(admin)):
    if provider not in ('gemini','openrouter'):raise HTTPException(404,'Unknown provider')
    return provider_probe(provider)
