"""Bounded, allowlisted source refresh. No fabricated entries and no paid cron."""
import asyncio,hashlib,os,re,logging
from datetime import datetime,timezone,timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
import httpx
from bs4 import BeautifulSoup
from sqlalchemy import Column,String,Text,DateTime
from fastapi import Depends
from .main import app,Base,engine,SessionLocal,db_session
FEEDS={
 'pib':('current_affairs','https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=1','Press Information Bureau'),
 'mpsc':('notification','https://t.me/s/official_mpsc','MPSC official Telegram channel'),
}
class OfficialItem(Base):
    __tablename__='official_feed_items'
    id=Column(String(64),primary_key=True)
    feed=Column(String(20),nullable=False,index=True)
    title=Column(Text,nullable=False)
    url=Column(String(600),nullable=False)
    published=Column(DateTime,nullable=False)
class FeedState(Base):
    __tablename__='official_feed_state'
    feed=Column(String(20),primary_key=True)
    checked=Column(DateTime)
    success=Column(DateTime)
    error=Column(String(100))
Base.metadata.create_all(engine)

def valid_url(url,hosts):
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.hostname in hosts and not p.username and not p.password and p.port in (None,443) and len(url)<=600
    except ValueError:return False

def date_utc(value):
    try:d=parsedate_to_datetime(value)
    except (ValueError,TypeError):
        d=datetime.fromisoformat(value.replace('Z','+00:00'))
    if not d.tzinfo:raise ValueError('Missing timezone')
    return d.astimezone(timezone.utc).replace(tzinfo=None)

def parse_pib(data):
    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():raise ValueError('Unsafe XML')
    root=ET.fromstring(data)
    result=[]
    for item in root.findall('.//item'):
        title=' '.join((item.findtext('title') or '').split())
        url=(item.findtext('link') or '').strip()
        if url.startswith('http://'):url='https://'+url[7:]
        if not title or not valid_url(url,{'pib.gov.in','www.pib.gov.in'}):continue
        try:published=date_utc(item.findtext('pubDate') or '')
        except (ValueError,TypeError):continue
        result.append((title[:300],url,published))
    return result

def parse_mpsc(data):
    soup=BeautifulSoup(data,'html.parser')
    result=[]
    for m in soup.select('.tgme_widget_message[data-post]'):
        post=m.get('data-post','')
        if not re.fullmatch(r'official_mpsc/\d+',post,re.I):continue
        ts=m.select_one('time[datetime]');body=m.select_one('.tgme_widget_message_text')
        if not ts or not body:continue
        # Only a headline/short excerpt, never full notification documents.
        title=' '.join(body.get_text(' ',strip=True).split())[:150]
        if not title:continue
        try:published=date_utc(ts['datetime'])
        except (ValueError,TypeError):continue
        result.append((title,'https://t.me/'+post,published))
    return result

def fetch(url):
    with httpx.Client(timeout=15,follow_redirects=False,headers={'User-Agent':'SpardhaAI/0.6 (official exam updates reader)'}) as client:
        with client.stream('GET',url) as r:
            r.raise_for_status();data=bytearray()
            for chunk in r.iter_bytes():
                data.extend(chunk)
                if len(data)>2_000_000:raise ValueError('Response too large')
    return bytes(data)

def refresh():
    for feed,(_,url,_) in FEEDS.items():
        with SessionLocal() as db:
            state=db.get(FeedState,feed)
            if not state:state=FeedState(feed=feed);db.add(state)
            now=datetime.utcnow()
            if state.checked and state.checked>now-timedelta(hours=6):continue
            state.checked=now
            try:
                rows=(parse_pib if feed=='pib' else parse_mpsc)(fetch(url))
                if not rows:raise ValueError('No valid records')
                for title,link,published in rows:
                    if published>now+timedelta(days=1):continue
                    key=hashlib.sha256((feed+'\0'+link).encode()).hexdigest()
                    if not db.get(OfficialItem,key):
                        db.add(OfficialItem(id=key,feed=feed,title=title,url=link,published=published))
                state.success=now;state.error=None
            except Exception as e:
                db.rollback()
                state=db.get(FeedState,feed) or FeedState(feed=feed)
                db.add(state);state.checked=now;state.error=type(e).__name__
                logging.warning('Official feed %s refresh failed: %s',feed,type(e).__name__)
            db.commit()

async def loop():
    while True:
        try:await asyncio.to_thread(refresh)
        except Exception:logging.exception('Official feed refresh failed')
        await asyncio.sleep(6*3600)

@app.on_event('startup')
async def start_feeds():
    if os.getenv('ENABLE_OFFICIAL_FEEDS','false').lower()=='true' or os.getenv('RENDER')=='true':
        app.state.feed_task=asyncio.create_task(loop())

@app.on_event('shutdown')
async def stop_feeds():
    task=getattr(app.state,'feed_task',None)
    if task:task.cancel()

@app.get('/api/updates')
def updates(db=Depends(db_session)):
    def iso(v):return v.isoformat()+'Z' if v else None
    out=[]
    for name,(kind,url,label) in FEEDS.items():
        state=db.get(FeedState,name)
        items=db.query(OfficialItem).filter_by(feed=name).order_by(OfficialItem.published.desc()).limit(30)
        out.append({'type':kind,'source':label,'source_url':url,'last_checked':iso(state.checked) if state else None,'last_success':iso(state.success) if state else None,'error':bool(state and state.error),'items':[{'title':i.title,'url':i.url,'published':iso(i.published)} for i in items]})
    return {'feeds':out,'schedule':'Every six hours while service is awake; free hosting may sleep.'}
