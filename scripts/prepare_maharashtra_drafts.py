"""Reconcile existing private OCR checkpoints into admin-only candidate batches.

No network, database, PDF upload or auto-publish. Only shortlisted question/option
fields and evidence metadata. No response sheets, raw OCR, candidate identifiers,
chosen answers, account information or official certification.
"""
import argparse,collections,hashlib,json,re,zipfile
from pathlib import Path

PRIVATE_LABEL=re.compile(r'(?i)\b(?:candidate\s*(?:name|id|number)|roll\s*(?:no\.?|number)|registration\s*(?:no\.?|number)|application\s*(?:no\.?|number)|user\s*id|mobile\s*(?:no\.?|number)|e-?mail\s*(?:id|address)|chosen\s*option|response\s*sheet|aadhaar)\b|उमेदवाराचे नाव|नोंदणी क्रमांक|आधार क्रमांक|मोबाईल क्रमांक')
PRIVATE_VALUE=re.compile(r'(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b|(?<!\d)(?:\+91[ -]?)?[6-9]\d{9}(?!\d)')
HASH=re.compile(r'^[0-9a-f]{64}$')
QID=re.compile(r'^\d{6,18}$')
def read(z,n):return json.loads(z.read(n))['records']
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def normalize(s):return ' '.join(s.split()) if isinstance(s,str) else ''
def safe_text(stem,opts):
    stem=normalize(stem)
    if not isinstance(opts,list):return None,'incomplete_text_or_options'
    opts=[normalize(x) for x in opts]
    if not 5<=len(stem)<=8000 or len(opts)!=4 or any(not 1<=len(x)<=2000 for x in opts) or len(set(x.casefold() for x in opts))!=4:return None,'incomplete_text_or_options'
    if PRIVATE_LABEL.search(stem+' '+' '.join(opts)) or PRIVATE_VALUE.search(stem+' '+' '.join(opts)):return None,'privacy_pattern_hold'
    return (stem,opts),None
def identity(r):return str(r.get('paper_sha256','')),str(r.get('question_id_candidate',''))
def flags_for(r):
    f=[]
    for key in ('flags','ocr_quality_flags'):
        for v in r.get(key) or []:
            if isinstance(v,str) and re.fullmatch(r'[A-Za-z0-9_:-]{1,80}',v):f.append(v)
    if r.get('conflict'):f.append('source_identity_conflict')
    if r.get('exact_text_duplicate_candidate'):f.append('possible_text_duplicate')
    return list(dict.fromkeys(f))[:15]
def make(r,year,key,kind,answer=None,notice=None,extra_flags=(),question_id=None):
    source_hash=r.get('paper_sha256','')
    if not HASH.fullmatch(source_hash):return None,'missing_source_digest'
    page=r.get('page') or r.get('page_start')
    if type(page) is not int or page<1:return None,'missing_source_page'
    if year=='2023' and page==1:return None,'first_page_privacy_hold'
    result,reason=safe_text(r.get('question_candidate'),r.get('options_candidate'))
    if not result:return None,reason
    stem,opts=result
    ev={'paper_sha256':source_hash,'record_key':key,'exam':'Talathi','year':year,'key_status':kind,'flags':list(dict.fromkeys(flags_for(r)+list(extra_flags)))[:20]}
    if question_id and QID.fullmatch(question_id):
        ev['question_id']=question_id
        ids=[str(x) for x in (r.get('option_id_candidates') or [])]
        if len(ids)==4 and len(set(ids))==4 and all(QID.fullmatch(x) for x in ids):ev['option_ids']=ids
    if notice:
        ev['official_notice_row']=notice['row'];url=notice.get('source_url','')
        if url.startswith('https://mahabhumi.gov.in/') and len(url)<=600:ev['official_notice_url']=url
    num=r.get('question_number_candidate')
    if year=='2019':num=r.get('ordinal_in_source')
    src=f"Talathi {year} · paper {source_hash[:16]}"
    return {'source':src,'page':page,'number':num if type(num) is int and 1<=num<=500 else None,'reference_id':key,
            'question':stem,'options':opts,'suggested_answer_index':answer if type(answer) is int and 0<=answer<=3 else None,
            'note':'PRIVATE OCR draft; no official final answer verified. Check original source, all options, translations, final key and rights.',
            'evidence':ev},None
def prepare(z):
    rows=[];holds=[];counts=collections.Counter();sources={}
    def collect(r,year,key,kind,**kwargs):
        source_hash=r.get('paper_sha256','')
        if HASH.fullmatch(source_hash):sources[source_hash]={'original_source_file':r.get('source_file'),'year':year}
        out,reason=make(r,year,key,kind,**kwargs)
        if out:rows.append(out);counts[year+':draft']+=1
        else:hold(r,year,key,reason)
    def hold(r,year,key,reason):
        holds.append({'year':year,'paper_sha256':r.get('paper_sha256'),'record_key':key,'page':r.get('page') or r.get('page_start'),'reason':reason});counts[year+':held_'+reason]+=1
    repairs={r['reference_id']:r for r in read(z,'talathi2019-repair-disposition.json')}
    for r in read(z,'talathi2019-normalized-candidates.json'):
        key='2019:'+sha(r['reference_id'])[:32];rep=repairs.get(r['reference_id'])
        sources[r['paper_sha256']]={'original_source_file':r.get('source_file'),'year':'2019'}
        if rep and (rep.get('requires_image') or rep.get('status')!='private_visual_printed_answer_matched'):
            hold(r,'2019',key,'source_defect_discarded_or_diagram');continue
        ans=r.get('printed_answer_index') if r.get('normalized_answer_text_matches') else None
        collect(r,'2019',key,'printed_compilation_only',answer=ans,extra_flags=['printed_answer_not_official']+(['visual_repair_required'] if rep else []))
    # Latest checkpoint: reconcile exact question/option IDs; do not infer selected/correct options.
    files=['talathi2023-text-candidates.json','talathi2023-layout-ocr-batch-32.json','talathi2023-text-recovery-batch23.json','talathi2023-geometric-id-discovery-batch-32.json','talathi2023-second-pass-batch-32.json','talathi2023-remaining-discovery-batch-32.json','talathi2023-continuation-batch-32.json','talathi2023-visual-text-review24.json','talathi2023-cumulative-unresolved-batch-32.json']
    groups=collections.defaultdict(list)
    for f in files:
        for r in read(z,f):
            ident=identity(r)
            if HASH.fullmatch(ident[0]) and QID.fullmatch(ident[1]):groups[ident].append(r)
    # All final-notice IDs that have a source-bound match. A notice may lack revised answer.
    notice={(r.get('paper_sha256'),str(r.get('question_id'))):r for r in read(z,'talathi2023-official-objection-final.json') if r.get('paper_sha256') and r.get('status')!='invalid_shift_in_web_extracted_table_review_original_pdf'}
    for ident,variants in sorted(groups.items()):
        candidates=[r for r in variants if r.get('question_candidate')]
        r=candidates[-1] if candidates else variants[-1];key='2023:'+ident[1];n=notice.get(ident)
        sources[ident[0]]={'original_source_file':r.get('source_file'),'year':'2023'}
        kind='no_final_key'
        if n:
            kind='official_full_marks_no_score' if n.get('decision')=='award_full_marks_exclude_from_graded_practice' else 'official_change_notice_no_option'
        if kind=='official_full_marks_no_score':
            hold(r,'2023',key,'official_full_marks');continue
        if not candidates:hold(r,'2023',key,'ID_only_missing_text');continue
        distinct={sha(json.dumps([normalize(x.get('question_candidate')),x.get('options_candidate')],ensure_ascii=False)) for x in candidates}
        opts={tuple(map(str,x.get('option_id_candidates') or [])) for x in variants if x.get('option_id_candidates')}
        collect(r,'2023',key,kind,notice=n,question_id=ident[1],extra_flags=(['alternative_ocr_transcriptions'] if len(distinct)>1 else [])+(['option_id_conflict'] if len(opts)>1 else []))
    # Older compilation keys: only two-pass printed-token agreement and unique
    # numbered question on the same file can be shown as a tentative suggestion.
    keys=collections.defaultdict(set)
    for r in read(z,'talathi-older-printed-key-crosscheck26.json'):
        if r.get('status')=='two_pass_agrees_prior_candidate':
            keys[(r['paper_sha256'],r['question_number_candidate'])].add(r['answer_index_candidate'])
    old=collections.defaultdict(list)
    for name in ['talathi-older-ocr-candidates.json','talathi-older-marathi-ocr26.json']:
        for i,r in enumerate(read(z,name)):
            number=r.get('question_number_candidate')
            identity_key='n:'+str(number) if type(number) is int and number>0 else 'p:'+str(r.get('page'))+':'+str(r.get('candidate_ordinal_on_page',i))
            old[(r['paper_sha256'],identity_key)].append(r)
    for (h,key),variants in sorted(old.items()):
        r=variants[-1];year=str(r['year']);key='older:'+sha(key)[:32]
        answers=keys.get((h,r.get('question_number_candidate')),set())
        # Conflicting duplicate question numbers are not safely linked.
        answer=next(iter(answers)) if len(answers)==1 and len(variants)==1 else None
        collect(r,year,key,'printed_compilation_only' if answer is not None else 'no_final_key',answer=answer,extra_flags=['question_number_conflict'] if len(variants)>1 else [])
    stable={(r['evidence']['paper_sha256'],r['evidence']['record_key']) for r in rows}
    if len(stable)!=len(rows):raise ValueError('Duplicate source identity')
    stats={'private_drafts':len(rows),'withheld':len(holds),'question_identity_groups_2023':len(groups),'source_files':len(sources),'suggested_printed_answers':sum(r['suggested_answer_index'] is not None for r in rows),'officially_verified_answers':0,'published':0,
           'by_year':dict(sorted(counts.items())),'evidence_types':dict(collections.Counter(r['evidence']['key_status'] for r in rows))}
    return rows,holds,sources,stats
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('checkpoint',type=Path);ap.add_argument('output',type=Path);a=ap.parse_args()
    if a.output.exists():raise ValueError('Refuse to overwrite private package')
    with zipfile.ZipFile(a.checkpoint) as z:rows,holds,sources,stats=prepare(z)
    a.output.mkdir(parents=True)
    for i in range(0,len(rows),500):
        (a.output/f'talathi-drafts-{i//500+1:02}.json').write_text(json.dumps({'candidates':rows[i:i+500]},ensure_ascii=False,separators=(',',':')),'utf8')
    (a.output/'withheld-and-source-manifest.json').write_text(json.dumps({'summary':stats,'held':holds,'source_lookup':sources},ensure_ascii=False,indent=2),'utf8')
    print(json.dumps(stats,ensure_ascii=False))
if __name__=='__main__':main()
