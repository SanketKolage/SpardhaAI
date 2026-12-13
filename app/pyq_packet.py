"""Pure, deterministic packet format for source-matched private MPSC review.

A catalog digest binds an exact transcription to the staged evidence. It
does not assert owner approval, publisher binary authentication or content rights.
"""
import base64,hashlib,json,re,struct
from urllib.parse import urlsplit

CATALOG_VERSION='mpsc-set-a-batch32'
YEARS={'2018','2019','2021','2022','2023','2024','2025'}
SHA=re.compile(r'^[0-9a-f]{64}$')
DIRECT='official_publisher_viewer_agreed'
MIRROR='supplied_and_public_mirror_agree_publisher_viewer_not_located'
def require(condition,message):
    if not condition:raise ValueError(message)
def hash_bytes(value):return hashlib.sha256(value).hexdigest()
def sha(value):return isinstance(value,str) and SHA.fullmatch(value) is not None
def item_key(packet):return f"{packet['year']}:A:{packet['number']}"
def packet_digest(packet):
    """Canonical JSON digest includes image identity/alt, not its base64 encoding."""
    data={k:v for k,v in packet.items() if k!='digest'}
    if data.get('diagram') is not None:
        data['diagram']={k:v for k,v in data['diagram'].items() if k!='png_b64'}
    return hash_bytes(json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8'))
def validate_packet(p):
    require(set(p)=={'year','number','booklet','exam','subject','page','en','mr','options_en','options_mr','options','correct','paper','paper_sha','key','key_sha','key_page','key_entry','evidence_status','evidence_url','diagram','digest'},'Unexpected packet fields')
    require(p['year'] in YEARS and p['booklet']=='A' and type(p['number']) is int and 1<=p['number']<=100,'Bad paper identity')
    require(p['exam']==('Group B/C' if p['year']=='2023' else 'Group C'),'Bad exam category')
    require(isinstance(p['subject'],str) and 2<=len(p['subject'])<=64,'Bad subject')
    require(type(p['page']) is int and 1<=p['page']<=100 and p['key_page']==(1 if p['number']<=50 else 2),'Bad source page')
    require(all(isinstance(p[x],str) and 5<=len(p[x])<=4000 for x in ('en','mr')),'Bad bilingual stem')
    for field in ('options_en','options_mr','options'):
        options=p[field]
        require(isinstance(options,list) and len(options)==4 and all(isinstance(x,str) and 0<len(x.strip())<=2000 for x in options),'Bad option text')
        require(len({x.strip().casefold() for x in options})==4,'Duplicate option text')
    require(type(p['correct']) is int and 0<=p['correct']<=3,'Bad answer option')
    require(isinstance(p['key_entry'],str) and len(p['key_entry'])<=60,'Bad key row')
    row=p['key_entry'].split()
    require(len(row)==5 and row[0]==str(p['number']) and row[1]==str(p['correct']+1),'Key row mismatch')
    require(all(sha(p[k]) for k in ('paper_sha','key_sha','digest')),'Invalid source digest')
    require(all(isinstance(p[k],str) and 1<=len(p[k])<=500 and p[k].endswith('.pdf') for k in ('paper','key')),'Bad source file')
    require(p['evidence_status'] in (DIRECT,MIRROR),'Bad key evidence status')
    require(isinstance(p['evidence_url'],str) and len(p['evidence_url'])<=600,'Bad evidence URL')
    url=urlsplit(p['evidence_url'])
    require(url.scheme=='https' and url.hostname and not url.username and not url.password,'Bad evidence URL')
    if p['evidence_status']==DIRECT:
        require(url.hostname=='mpsc.gov.in','Direct evidence must be publisher viewer')
    if p['diagram'] is not None:
        d=p['diagram'];require(isinstance(d,dict) and set(d)=={'sha256','alt_en','alt_mr','png_b64'},'Bad diagram packet')
        require(sha(d['sha256']) and all(isinstance(d[x],str) and 5<=len(d[x])<=500 for x in ('alt_en','alt_mr')),'Bad diagram metadata')
        require(isinstance(d['png_b64'],str) and 1<=len(d['png_b64'])<=400000,'Diagram size exceeds limit')
        try:img=base64.b64decode(d['png_b64'],validate=True)
        except Exception:raise ValueError('Invalid PNG base64')
        require(len(img)<=300000 and img[:8]==b'\x89PNG\r\n\x1a\n' and img[8:16]==b'\x00\x00\x00\rIHDR' and len(img)>=33,'Bad PNG')
        w,h=struct.unpack('>II',img[16:24])
        require(0<w<=3000 and 0<h<=3000 and w*h<=5_000_000,'Bad PNG dimensions')
        require(hash_bytes(img)==d['sha256'],'Diagram digest mismatch')
    require(packet_digest(p)==p['digest'],'Packet digest mismatch')
    return p
