"""No-key, bounded official-source retrieval. Outbound requests never include student prompts."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from threading import Lock
from time import monotonic
from types import SimpleNamespace
from urllib.parse import urlsplit
import re
import httpx
from .local_rag import rank, citation

@dataclass(frozen=True)
class Site:
    key: str
    title: str
    url: str
    language: str
    terms: tuple[str,...]

SITES = (
    Site('mh_en','Maharashtra SDMA — State overview','https://sdma.maharashtra.gov.in/en/maharashtra/','en',('maharashtra','konkan','vidarbha','marathwada','sahyadri','satpura','district','coastline')),
    Site('mh_mr','महाराष्ट्र राज्य आपत्ती व्यवस्थापन प्राधिकरण — राज्याचा दृष्टिक्षेप','https://sdma.maharashtra.gov.in/महाराष्ट्र/','mr',('महाराष्ट्र','कोकण','विदर्भ','मराठवाडा','सह्याद्री','सातपुडा','जिल्ह','समुद्रकिनार')),
    Site('gaz_en','Maharashtra State Gazetteers — Introduction','https://gazetteers.maharashtra.gov.in/en/about-department/introduction/','en',('gazetteer','gazetteers')),
    Site('president_en','President of India — Secretariat','https://www.presidentofindia.gov.in/about-presidents-secretariat','en',('president of india','president secretariat','राष्ट्रपती')),
    Site('eci_en','Election Commission of India — Model Code of Conduct','https://www.eci.gov.in/mcc','en',('election commission','model code of conduct','article 324','निवडणूक आयोग','आचारसंहिता')),
    Site('rbi_en','Reserve Bank of India — About','https://rbi.org.in/scripts/AboutUsDisplay.aspx','en',('reserve bank','rbi','रिझर्व्ह बँक','भारतीय रिझर्व्ह')),
    Site('pune_mr','भूजल सर्वेक्षण आणि विकास यंत्रणा — पुणे','https://gsda.maharashtra.gov.in/pune/','mr',('पुणे विभाग','पुणे जिल्ह','भूजल')),
)
HOSTS = frozenset(urlsplit(s.url).hostname for s in SITES)
TTL=timedelta(hours=12)
RETRY=timedelta(minutes=15)
MAX_BYTES=1_000_000
_cache={}
_locks={s.key:Lock() for s in SITES}

def now(): return datetime.now(timezone.utc).replace(tzinfo=None)
def stamp(d): return d.isoformat()+'Z' if d else None
def allowed(url):
    try:
        p=urlsplit(url)
        return p.scheme=='https' and p.hostname in HOSTS and p.port in (None,443) and not p.username and not p.password and not p.query and not p.fragment and any(s.url==url for s in SITES)
    except ValueError:return False

def extract(data):
    from bs4 import BeautifulSoup
    soup=BeautifulSoup(data,'html.parser')
    for x in soup.select('script,style,nav,footer,header,aside,form,iframe,noscript,.breadcrumb,.social-share,.skip-to-content'):x.decompose()
    main=soup.select_one('main, #main, #content, .page-content, .content-area, article, #main-content, .main-content')
    if not main:raise ValueError('Official article container missing')
    parts=[]
    for el in main.select('p, li, h2, h3'):
        if el.find_parent('li') and el.name=='p':continue
        line=' '.join(el.get_text(' ',strip=True).split())
        if 35<=len(line)<=2500 and line not in parts:parts.append(line)
    content='\n'.join(parts)[:14000]
    if len(content)<140:raise ValueError('Official source text insufficient')
    return content

def fetch(site):
    if not allowed(site.url):raise ValueError('Source not allowlisted')
    started=monotonic()
    with httpx.Client(timeout=httpx.Timeout(4.0,connect=3.0),trust_env=False,follow_redirects=False,
                      headers={'User-Agent':'SpardhaAI/0.10 official-source reader','Accept':'text/html'}) as client:
        with client.stream('GET',site.url) as response:
            # Reject unexpected redirects, never forward a user URL.
            response.raise_for_status()
            if 'text/html' not in response.headers.get('content-type','').lower():raise ValueError('Expected HTML')
            data=bytearray()
            for chunk in response.iter_bytes(chunk_size=8192):
                data.extend(chunk)
                if len(data)>MAX_BYTES or monotonic()-started>7:raise ValueError('Source budget exceeded')
    return extract(bytes(data))

def get(site):
    t=now();entry=_cache.get(site.key,{})
    if entry.get('checked') and t-entry['checked'] < (RETRY if entry.get('error') else TTL):return entry
    lock=_locks[site.key]
    if not lock.acquire(blocking=False):return entry
    try:
        entry=_cache.get(site.key,{})
        if entry.get('checked') and t-entry['checked'] < (RETRY if entry.get('error') else TTL):return entry
        try:
            body=fetch(site)
            entry={'body':body,'checked':t,'success':now(),'error':None}
        except (httpx.HTTPError,ValueError,UnicodeError,OSError) as exc:
            entry={**entry,'checked':t,'error':type(exc).__name__}
        _cache[site.key]=entry
        return entry
    finally:lock.release()

def status():
    return [{'key':s.key,'title':s.title,'url':s.url,'language':s.language,
             'checked':stamp(_cache.get(s.key,{}).get('checked')),'success':stamp(_cache.get(s.key,{}).get('success')),
             'error':_cache.get(s.key,{}).get('error')} for s in SITES]

def state_fact(query,lang,docs):
    """For common count questions, use a contextual aggregate fact instead
    of a high-scoring paragraph about a subset of districts."""
    from .question_generation import DEVA
    text=' '.join(query.casefold().rstrip('?.।!').split())
    # Deliberately narrow question intents: no answering heatwave/district
    # subsets or unrelated statistics merely because they contain 'district'.
    district=bool(re.fullmatch(r'(?:maharashtra (?:total )?districts|(?:how many|total number of) (?:total )?districts (?:(?:are (?:there )?in|does) )?maharashtra(?: have)?|districts in maharashtra|महाराष्ट्र(?:ात|ातील|ामध्ये)?(?: एकूण)? किती जिल्हे(?: आहेत)?|महाराष्ट्र(?:ात|ातील|ामध्ये)? जिल्हे किती(?: आहेत)?|महाराष्ट्र जिल्हे)',text))
    coast=bool(re.fullmatch(r'(?:maharashtra(?:’s|\'s)? coastline(?: length)?|(?:what is the |how long is )maharashtra(?:’s|\'s)? coastline(?: length)?|महाराष्ट्र(?:ाचा|ातील)? समुद्रकिनारा किती(?: किमी)?(?: लांब| लांबीचा)?(?: आहे)?|महाराष्ट्र समुद्रकिनारा)',text))
    if not (district or coast):return None
    for d in sorted(docs,key=lambda d:d.language!=lang):
        if d.id not in ('live-mh_en','live-mh_mr'):continue
        # Match a complete aggregate sentence and avoid any subset counts.
        for sentence in re.split(r'(?<=[.!?।])\s+|\n+',d.body):
            t=sentence.casefold().translate(DEVA)
            if district:
                regex=r'\b(?:divided|division)\b.{0,120}?\b(\d{1,3}) districts\b' if d.language=='en' else r'प्रशासकीयदृष्ट्या.{0,160}?(\d{1,3})\s*जिल्ह्यांमध्ये विभागणी'
            else:
                regex=r'\b(\d{2,4})\s*[-– ]\s*kilometer[- ]long coastline' if d.language=='en' else r'(\d{2,4})\s*किमी लांबीचा समुद्रकिनारा'
            m=re.search(regex,t)
            if not m:continue
            value=int(m.group(1))
            if not 0<value<5000:continue
            if lang=='mr':
                answer=f'महाराष्ट्रात {value} जिल्हे आहेत.' if district else f'महाराष्ट्राचा समुद्रकिनारा सुमारे {value} किमी लांब आहे.'
                answer+='\nस्रोत: महाराष्ट्र राज्य आपत्ती व्यवस्थापन प्राधिकरणाचा राज्याचा दृष्टिक्षेप.'
            else:
                answer=f'Maharashtra has {value} districts.' if district else f'Maharashtra has a coastline of approximately {value} km.'
                answer+='\nSource: Maharashtra SDMA state overview.'
            return {'mode':'live_official_fact','retrieval':'official_contextual_fact_extraction','answer':answer,
                    'citations':[{'id':d.id,'title':d.title,'url':d.url,'kind':'live_official','source_reference':d.source_reference,'excerpt':sentence[:650]}]}
    return None

def lookup(query,lang):
    q=query.casefold()
    matches=[s for s in SITES if any(term in q for term in s.terms)]
    # Cross-language Maharashtra route, but prefer the requested language.
    if any(s.key.startswith('mh_') for s in matches):
        matches=[s for s in SITES if s.key.startswith('mh_') or s in matches]
    matches.sort(key=lambda s:(s.language!=lang,-sum(term in q for term in s.terms)))
    # Only one external request per tutor lookup; cached related documents
    # can still participate in the hybrid ranking below.
    docs=[]
    for i,s in enumerate(matches):
        row=get(s) if i==0 else _cache.get(s.key,{})
        if not row.get('success') or now()-row['success']>TTL:continue
        docs.append(SimpleNamespace(id='live-'+s.key,title=s.title,body=row['body'],url=s.url,
                    kind='live_official',source_reference='Fetched '+stamp(row['success']),language=s.language))
    fact=state_fact(query,lang,docs)
    if fact:return fact
    cleaned=re.sub(r'\b(?:how many|does|have|has|tell me|please|what is)\b',' ',query,flags=re.I)
    cleaned=re.sub(r'किती|आहेत|आहे|माहिती द्या',' ',cleaned)
    hits=rank(cleaned.strip() or query,docs,limit=2)
    if not hits:return None
    h=hits[0]; c=citation(h); excerpt=h.passage.text[:650];
    if len(h.passage.text)>650:
        cut=max(excerpt.rfind('. '),excerpt.rfind('। '))
        if cut>=150:excerpt=excerpt[:cut+1]
        else:excerpt=excerpt.rsplit(' ',1)[0]+'…'
    c['excerpt']=excerpt
    # The extracted excerpt remains explicitly separate from reviewed answers.
    # Never claim it establishes an official answer key.
    prefix='अधिकृत संकेतस्थळावरील संबंधित उतारा (मूळ भाषा; प्रश्नाचे निश्चित उत्तर नाही):' if lang=='mr' else 'Related official website excerpt (original language; not a verified exam answer):'
    return dict(mode='live_official_excerpt',retrieval='official_allowlist_bm25_sparse_char_rrf',answer=prefix+'\n'+excerpt,citations=[c])
