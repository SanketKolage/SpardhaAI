"""Offline bilingual hybrid retrieval. No API calls, neural weights or secrets.

BM25 ranks lexical terms, and cosine ranks deterministic sparse character
n-gram vectors. Reciprocal-rank fusion combines the two. A small, explicit
bilingual vocabulary provides limited Marathi/English query expansion; it
is not a neural multilingual embedding or translation model.
"""
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
import math
import re
import unicodedata
import zlib

DIGITS=str.maketrans('०१२३४५६७८९','0123456789')
STOP=set('a an the and or of in on to for from under is are was were be by as with at it this that what which who when where why how about explain describe tell me give please question answer correct option options following find select state meaning आहे आहेत होता होती होते हा ही हे या त्या काय कोण कोणता कोणती कोणते कोणत्या कुठे कधी कसा कशी कसे का सांगा स्पष्ट करा माहिती द्या म्हणजे प्रश्न उत्तर योग्य पर्याय खालील पैकी कोणत्या विषयी बद्दल मध्ये च्या ला चे ची व आणि किंवा एक'.split())
# Only aliases, not factual content or purported translations of answers.
ALIASES=[
 ('godavari','गोदावरी'),('river','नदी'),('maharashtra','महाराष्ट्र'),
 ('constitution','संविधान','राज्यघटना'),('article','कलम','अनुच्छेद'),
 ('fundamental rights','मूलभूत अधिकार','मूलभूत हक्क'),
 ('finance commission','वित्त आयोग','वित्त आयोगाचे','वित्त आयोगाची','वित्त आयोगाच्या','वित्त आयोगाला','वित्त आयोगाबद्दल'),
 ('tax revenue','कर महसूल'),('revenue sharing','महसूल वाटप','महसुलाचे वाटप'),
 ('financial grants','आर्थिक अनुदान'),('municipality','नगरपालिका','नगरपालिकांचे'),
 ('union','केंद्र','केंद्र सरकार'),('states','राज्ये','राज्यांना','राज्यांचे'),
 ('parliament','संसद'),('lok sabha','लोकसभा'),('rajya sabha','राज्यसभा'),
 ('governor','राज्यपाल'),('president','राष्ट्रपती'),
 ('panchayat','पंचायत'),('pune','पुणे'),('mumbai','मुंबई'),
 ('shivaji','शिवाजी'),('history','इतिहास'),('geography','भूगोल'),
 ('economy','अर्थव्यवस्था'),('inflation','महागाई','चलनवाढ'),
 ('science','विज्ञान'),('mathematics','गणित'),('polity','राज्यशास्त्र'),
 ('population','लोकसंख्या'),('census','जनगणना'),('district','जिल्हा'),
 ('climate','हवामान'),('rainfall','पर्जन्य','पाऊस'),
 ('agriculture','शेती','कृषी'),('forest','वन','जंगल'),
 ('water','पाणी','जल'),('movement','चळवळ','आंदोलन'),
 ('independence','स्वातंत्र्य'),('tax','कर'),('budget','अर्थसंकल्प'),
 ('education','शिक्षण'),('health','आरोग्य'),('election','निवडणूक'),
 ('chief minister','मुख्यमंत्री'),('fundamental duties','मूलभूत कर्तव्ये'),
 ('percentage','टक्केवारी'),('average','सरासरी'),('ratio','गुणोत्तर'),
 ('profit','नफा'),('loss','तोटा'),('interest','व्याज'),
]
MAX_PASSAGE=750

def normalize(text):
    return unicodedata.normalize('NFC',str(text)).casefold().translate(DIGITS)

def words(text,remove_stop=True):
    chunks=[];buf=[]
    for char in normalize(text):
        cat=unicodedata.category(char)[0]
        if cat in ('L','N','M'):
            buf.append(char)
        elif buf:
            chunks.append(''.join(buf));buf=[]
    if buf:chunks.append(''.join(buf))
    return [w for w in chunks if w and (not remove_stop or w not in STOP)]

def canonical(text):
    return ' '.join(normalize(text).strip().rstrip('?？').split())

# Preserve alias phrases as groups; only queries expand. Avoid a large
# dictionary of invented spellings or claims.
ALIAS_TOKENS=[tuple(tuple(words(a,False)) for a in group) for group in ALIASES]

# Output-format instructions do not describe the study subject. Strip only
# explicit boundary phrases, not bare language words such as "Marathi grammar".
FORMAT_SUFFIX=re.compile(r'(?:\s+)(?:in (?:marathi|english)|with (?:an? |one )?examples?|मराठीत|इंग्रजीत|उदाहरणासह|उदाहरणासहित)\s*$',re.I)
LANG_SUFFIX=re.compile(r'(?:\s+)(in marathi|in english|मराठीत|इंग्रजीत)\s*$',re.I)
def study_query(text):
    clean=normalize(text).strip().rstrip('?!।. ').strip()
    requested=None
    while clean:
        lang=LANG_SUFFIX.search(clean)
        if lang and requested is None:
            requested='mr' if lang.group(1) in ('in marathi','मराठीत') else 'en'
        match=FORMAT_SUFFIX.search(clean)
        if not match:break
        clean=clean[:match.start()].rstrip(' ,;:-')
    return clean,requested

def requested_language(text,default):
    return study_query(text)[1] or default

def query_groups(text):
    ts=words(study_query(text)[0])
    result=[];i=0
    while i<len(ts):
        matches=[]
        for group in ALIAS_TOKENS:
            for a in group:
                if tuple(ts[i:i+len(a)])==a:matches.append((len(a),group))
        if matches:
            n,g=max(matches,key=lambda x:x[0]); result.append(tuple(g));i+=n
        else:
            result.append(((ts[i],),));i+=1
    unique=[]
    for x in result:
        if x not in unique:unique.append(x)
    return unique[:40]

@lru_cache(maxsize=1024)
def token_grams(token):
    token='^'+token+'$'
    return frozenset(token[i:i+n] for n in (2,3) for i in range(len(token)-n+1))

def fuzzy(a,b):
    if a==b:return True
    if len(a)<5 or len(b)<5 or a[0]!=b[0] or a.isdigit() or b.isdigit():return False
    aa=token_grams(a);bb=token_grams(b)
    return len(aa&bb)/max(len(aa),len(bb),1)>=.63

def group_hit(group,terms,fuzz=False):
    for phrase in group:
        if all(w in terms or (fuzz and any(fuzzy(w,t) for t in terms)) for w in phrase):return True
    return False

def vector(tokens):
    counts=Counter()
    for token in tokens:
        wrapped='^'+token+'$'
        for n in (2,3,4):
            for i in range(len(wrapped)-n+1):
                idx=zlib.crc32(wrapped[i:i+n].encode('utf8'))%65536
                counts[idx]+=1
    weights={i:1+math.log(v) for i,v in counts.items()}
    norm=math.sqrt(sum(v*v for v in weights.values()))
    return {i:v/norm for i,v in weights.items()} if norm else {}

def cosine(a,b):
    if len(a)>len(b):a,b=b,a
    return sum(v*b.get(i,0) for i,v in a.items())

def passages(text):
    """Preserve source text, prefer sentence/line boundaries, cap chunks."""
    result=[];current=''
    for sent in re.split(r'(?<=[.!?।])\s+|\n+',text.strip()):
        sent=sent.strip()
        while len(sent)>MAX_PASSAGE:
            p=sent.rfind(' ',0,MAX_PASSAGE)
            if p<MAX_PASSAGE//2:p=MAX_PASSAGE
            if current:result.append(current);current=''
            result.append(sent[:p]);sent=sent[p:].strip()
        if not sent:continue
        if current and len(current)+len(sent)+1>MAX_PASSAGE:
            result.append(current);current=''
        current=(current+' '+sent).strip()
    if current:result.append(current)
    return result

@dataclass(frozen=True)
class Passage:
    doc_id: str
    ordinal: int
    text: str
    title: str

# Memory bounded for a small free instance; DB supplies the current allowlist
# on every request. Revoked/edited records are never looked up from this cache.
@lru_cache(maxsize=2048)
def lexical_features(text):
    return Counter(words(text))

@lru_cache(maxsize=256)
def features(text):
    c=lexical_features(text)
    return c,vector(list(c.elements()))

@dataclass(frozen=True)
class Hit:
    doc: object
    passage: Passage
    coverage: float
    lexical: float
    similarity: float
    exact_question: bool=False

def exact_question(query,doc):
    q=canonical(query)
    return len(q)>=8 and q in (canonical(getattr(doc,'stem_en','')),canonical(getattr(doc,'stem_mr','')))

def rank(query,docs,limit=4):
    # Exact matches are evaluated across the complete current corpus and
    # returned together so conflicting answers cannot be hidden by top-k.
    docs=list(docs)
    exact_docs=[d for d in docs if exact_question(query,d)]
    if exact_docs:
        return [Hit(d,Passage(str(d.id),0,getattr(d,'stem_mr','') if re.search(r'[\u0900-\u097f]',query) else getattr(d,'stem_en',d.title),d.title),1.0,1.0,1.0,True) for d in exact_docs]
    groups=query_groups(query)
    if not groups:return []
    qv=vector([w for g in groups for phrase in g for w in phrase])
    # Pre-filter using a strong evidence gate: at least 2/3 of distinct query
    # concepts (all for 1–2), with one lexical or conservatively fuzzy match.
    # This intentionally refuses some plausible paraphrases.
    required=math.ceil(len(groups)*2/3)
    numeric_groups={i for i,g in enumerate(groups) if len(g)==1 and len(g[0])==1 and g[0][0].isdigit()}
    candidates=[];freq=Counter();total=0;length_sum=0
    for doc in docs:
        exact=exact_question(query,doc)
        for ordinal,txt in enumerate(passages(doc.body)):
            p=Passage(str(doc.id),ordinal,txt,doc.title)
            c=lexical_features(txt)
            total+=1;length_sum+=sum(c.values())
            # Terms in a chunk, not only the title, gate retrieval.
            terms=set(c)
            hits=[group_hit(g,terms) for g in groups]
            for i,h in enumerate(hits):
                if h:freq[i]+=1
            covered=sum(h or group_hit(g,terms,True) for h,g in zip(hits,groups))
            if not exact and (covered<required or any(not hits[i] for i in numeric_groups)):continue
            sim=cosine(qv,features(txt)[1])
            if not exact and not any(hits) and sim<.27:continue
            candidates.append((doc,p,c,sum(c.values()),covered/len(groups),sim,exact))
    if not candidates:return []
    avg=max(1,length_sum/max(1,total))
    scored=[]
    for doc,p,c,n,cov,sim,exact in candidates:
        s=0
        for i,g in enumerate(groups):
            tf=max((min(c.get(w,0) for w in phrase) for phrase in g),default=0)
            if tf:
                idf=math.log(1+(total-freq[i]+.5)/(freq[i]+.5))
                s+=idf*(tf*2.2)/(tf+1.2*(.25+.75*n/avg))
        scored.append(Hit(doc,p,cov,s,sim,exact))
    tie=lambda h:(str(h.doc.id),h.passage.ordinal)
    ordered_lex=sorted(scored,key=lambda h:(not h.exact_question,-h.lexical,-h.coverage,tie(h)))[:32]
    ordered_vec=sorted(scored,key=lambda h:(not h.exact_question,-h.similarity,-h.coverage,tie(h)))[:32]
    fused={}
    for rs in (ordered_lex,ordered_vec):
        for i,h in enumerate(rs):
            k=tie(h);fused[k]=(fused.get(k,(0,h))[0]+1/(20+i),h)
    ranked=sorted(fused.values(),key=lambda x:(not x[1].exact_question,-x[1].coverage,-x[0],tie(x[1])))
    result=[];seen=set()
    for _,h in ranked:
        if h.passage.doc_id in seen:continue
        result.append(h);seen.add(h.passage.doc_id)
        if len(result)>=limit:break
    return result

def citation(hit):
    d=hit.doc
    url=getattr(d,'url','') or ''
    if not re.match(r'^https?://[^\s]+$',url,re.I):url=''
    return {'id':d.id,'title':d.title,'url':url,'excerpt':hit.passage.text,
            'kind':getattr(d,'kind','source'),'source_reference':getattr(d,'source_reference','')}

def local_answer(query,hits,language):
    mr=language=='mr'
    method='bm25_sparse_char_cosine_rrf'
    if not hits:
        return {'mode':'no_verified_sources','retrieval':method,'answer':'या प्रश्नासाठी पुरेसा संदर्भ सापडला नाही. कृपया पडताळलेले साहित्य किंवा शिक्षकाचा सल्ला घ्या.' if mr else 'No sufficiently relevant reviewed reference was found. Please consult reviewed study material or an educator.','citations':[]}
    # Only an exact stem match permits giving the recorded correct MCQ option.
    exact=[h for h in hits if h.exact_question and getattr(h.doc,'correct_option',None) is not None]
    if exact:
        answers={(h.doc.correct_option,canonical(h.doc.answer_label)) for h in exact}
        if len(answers)>1:
            return {'mode':'conflicting_sources','retrieval':method,'answer':'जुळलेल्या प्रश्नांच्या उत्तरांमध्ये फरक आहे. शिक्षकाकडून पडताळणी करा.' if mr else 'The matching reviewed questions conflict. Please ask an educator to resolve the answers.','citations':[citation(h) for h in exact[:8]]}
        h=exact[0];d=h.doc
        explanation=d.explanation_mr if mr else d.explanation_en
        a=(f'जुळलेला मूळ प्रश्न — नोंदवलेले उत्तर: पर्याय {d.correct_option+1}: {d.answer_label}.' if mr else f'Exact reviewed question — recorded answer: option {d.correct_option+1}: {d.answer_label}.')
        if explanation:a+='\n'+explanation[:900]
        a+='\n'+('संदर्भ: ' if mr else 'Reference: ')+d.source_reference
        return {'mode':'local_exact_question','retrieval':method,'answer':a,'citations':[citation(h)]}
    # For non-exact matches, never promote a different MCQ key to an answer.
    h=hits[0];d=h.doc
    if getattr(d,'kind','source')=='question':
        intro='संबंधित पडताळलेला प्रश्न (आपल्या प्रश्नाचे निश्चित उत्तर नाही):' if mr else 'Related reviewed question (not an exact answer to your question):'
        excerpt=d.stem_mr if mr else d.stem_en
    else:
        intro='संबंधित पडताळलेल्या स्रोतातील उतारा (मूळ भाषेत):' if mr else 'Relevant reviewed source excerpt (original language):'
        excerpt=h.passage.text
    c=citation(h);c['excerpt']=excerpt
    return {'mode':'local_source_excerpt','retrieval':method,'answer':intro+'\n'+excerpt[:1200]+'\n'+('हा संदर्भाधारित उतारा आहे; नवीन उत्तर तयार केलेले नाही.' if mr else 'This is a retrieved excerpt, not a newly generated answer.'),'citations':[c]}
