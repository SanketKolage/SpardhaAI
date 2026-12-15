"""Persistent bounded request counters; no raw IPs, emails, or auth tokens stored."""
import hashlib,hmac,time
from datetime import datetime,timedelta
from sqlalchemy import Column,String,Integer,DateTime
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from .main import ensure_schema
from .main import Base,engine,SessionLocal,SECRET_KEY

class RequestWindow(Base):
    __tablename__='request_windows'
    bucket=Column(String(64),primary_key=True)
    window=Column(Integer,primary_key=True)
    hits=Column(Integer,nullable=False)
    expires=Column(DateTime,nullable=False,index=True)

ensure_schema()
def bucket_key(group,identity):
    return hmac.new(SECRET_KEY.encode(),(group+'\x00'+identity).encode(),hashlib.sha256).hexdigest()

def allow(group,identity,limit,seconds=60,now=None):
    """Atomic upsert; a shared PostgreSQL backend enforces across workers/restarts."""
    now=time.time() if now is None else now
    window=int(now)//seconds
    key=bucket_key(group,identity)
    expires=datetime.utcfromtimestamp((window+2)*seconds)
    with SessionLocal() as db:
        # Only retain recent counters. Cleanup runs once in approximately 64 requests.
        if (hashlib.sha256((key+str(window)).encode()).digest()[0] & 63)==0:
            db.query(RequestWindow).filter(RequestWindow.expires<datetime.utcfromtimestamp(now)).delete(synchronize_session=False)
        insert=pg_insert if engine.dialect.name=='postgresql' else sqlite_insert
        stmt=insert(RequestWindow).values(bucket=key,window=window,hits=1,expires=expires)
        stmt=stmt.on_conflict_do_update(index_elements=['bucket','window'],set_={'hits':RequestWindow.hits+1},where=RequestWindow.hits<limit).returning(RequestWindow.hits)
        hit=db.execute(stmt).scalar_one_or_none()
        db.commit()
        return hit is not None


def window_status(db,group,identity,limit,seconds=60,now=None):
    """Read current shared counter without incrementing it or storing identity."""
    now=time.time() if now is None else now
    window=int(now)//seconds
    row=db.get(RequestWindow,(bucket_key(group,identity),window))
    used=row.hits if row else 0
    return {'limit':limit,'used':used,'remaining':max(0,limit-used),
            'reset_at':datetime.utcfromtimestamp((window+1)*seconds).isoformat()+'Z'}
