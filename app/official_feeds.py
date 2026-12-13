"""Bounded, allowlisted source refresh. No fabricated entries and no paid cron."""
import asyncio,hashlib,os,re,logging
from datetime import datetime,timezone,timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit,urljoin
import xml.etree.ElementTree as ET
import httpx
from bs4 import BeautifulSoup
from sqlalchemy import Column,String,Text,DateTime
from fastapi import Depends
from .main import ensure_schema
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
ensure_schema()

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

PIB_ARCHIVE='https://www.pib.gov.in/allrelease.aspx?lang=1&reg=1'
def parse_pib_archive(data):
    soup=BeautifulSoup(data,'html.parser')
    rows=[]
    for item in soup.select('li'):
        a=item.find('a',href=True)
        if not a:continue
        link=urljoin(PIB_ARCHIVE,a['href'])
        if not valid_url(link,{'pib.gov.in','www.pib.gov.in'}) or not re.search(r'/pressrele(?:a)?se(?:page|detail)?\.aspx\?',link,re.I):continue
        title=' '.join(a.get_text(' ',strip=True).split())
        match=re.search(r'Posted on:\s*(\d{1,2} [A-Za-z]{3} \d{4})',item.get_text(' ',strip=True),re.I)
        if not title or not match:continue
        try:published=datetime.strptime(match[1],'%d %b %Y')
        except ValueError:continue
        rows.append((title[:150],link,published))
    return rows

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
    hosts={'pib.gov.in','www.pib.gov.in'} if urlsplit(url).hostname in {'pib.gov.in','www.pib.gov.in'} else {'t.me'}
    with httpx.Client(timeout=15,follow_redirects=False,headers={'User-Agent':'SpardhaAI/0.6 (official exam updates reader)'}) as client:
        for attempt in range(4):
            if not valid_url(url,hosts):raise ValueError('Unsafe redirect')
            with client.stream('GET',url) as r:
                if r.is_redirect:
                    url=urljoin(url,r.headers.get('location',''))
                    continue
                r.raise_for_status();data=bytearray()
                for chunk in r.iter_bytes():
                    data.extend(chunk)
                    if len(data)>2_000_000:raise ValueError('Response too large')
                return bytes(data)
    raise ValueError('Too many redirects')

def refresh(force_failed=False):
    for feed,(_,url,_) in FEEDS.items():
        with SessionLocal() as db:
            state=db.get(FeedState,feed)
            if not state:state=FeedState(feed=feed);db.add(state)
            now=datetime.utcnow()
            if not (force_failed and state.error) and state.checked and state.checked>now-(timedelta(minutes=15) if state.error else timedelta(hours=6)):continue
            state.checked=now
            try:
                if feed=='pib':
                    try:rows=parse_pib(fetch(url))
                    except Exception:rows=[]
                    if not rows:rows=parse_pib_archive(fetch(PIB_ARCHIVE))
                else:rows=parse_mpsc(fetch(url))
                rows=[r for r in rows if r[2]<=now+timedelta(days=1)]
                if not rows:raise ValueError('No valid records')
                for title,link,published in rows:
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
    first=True
    while True:
        try:await asyncio.to_thread(refresh,first)
        except Exception:logging.exception('Official feed refresh failed')
        first=False
        await asyncio.sleep(15*60)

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
        out.append({'type':kind,'source':label,'source_url':PIB_ARCHIVE if name=='pib' else url,'last_checked':iso(state.checked) if state else None,'last_success':iso(state.success) if state else None,'error':bool(state and state.error),'items':[{'title':i.title,'url':i.url,'published':iso(i.published)} for i in items]})
    return {'feeds':out,'schedule':'Every six hours while service is awake; free hosting may sleep.'}
