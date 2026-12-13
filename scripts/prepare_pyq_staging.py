"""Offline preflight and candidate-only staging export for a private PYQ checkpoint.

This does not connect to a database, upload anything, or approve content.
The checkpoint itself is not a trusted publisher signature. An educator must
verify provenance, source text, and answers before approving any question.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import zipfile

MAX_JSON=30_000_000
SHA=re.compile(r'^[0-9a-f]{64}$')
TEXT_STATUS='source_matched'
IMAGE_STATUS='diagram_source_matched'

def check(ok,message):
    if not ok:raise ValueError(message)

def read_member(z,name):
    info=z.getinfo(name)
    check(info.file_size<=MAX_JSON, 'JSON member too large')
    return json.loads(z.read(info))

def index(rows,number='question_number'):
    out={}
    for r in rows:
        k=(str(r['year']),r[number])
        check(k not in out and type(k[1]) is int and 1<=k[1]<=100,'Duplicate or invalid question identity')
        out[k]=r
    return out

def sha(v):return isinstance(v,str) and SHA.fullmatch(v) is not None

def check_text(r):
    for lang in ('en','mr'):
        v=r[lang]
        check(isinstance(v,str) and 5<=len(v)<=4000,'Invalid question text')
        options=r['options_'+lang]
        check(isinstance(options,list) and len(options)==4 and all(isinstance(o,str) and 0<len(o.strip())<=2000 for o in options),'Invalid option text')
        check(len({o.strip().casefold() for o in options})==4,'Duplicate options')
    check(len(r['en']+'\n'+r['mr'])<=16000,'Bilingual text exceeds staging schema')

def validate_record(r,identity,p,v,diagram):
    y,n=identity
    check(r['publishable'] is False and r['owner_review_required'] is True,'Unexpected owner approval or publication status')
    check(r.get('owner_certified',False) is False,'Unexpected certification')
    check(r['booklet']==p['booklet']==v['booklet']=='A','Booklet mismatch')
    check(r['source_file']==p['source']==v['source_paper'],'Paper identity mismatch')
    check(r['key_source']==p['key']==v['supplied_key'],'Key identity mismatch')
    page=r['page'] if diagram else r['page_number']
    check(page==p['page'] and type(page) is int and page>0,'Paper page mismatch')
    check(sha(r['paper_sha']) and sha(r['key_sha']),'Missing source hash')
    correct=r['correct'];key=r['key_entry'].split()
    check(type(correct) is int and 0<=correct<=3,'Invalid or cancelled answer')
    check(len(key)==5 and key[0]==str(n) and key[1]==str(correct+1),'Supplied Set A row mismatch')
    check(r['key_page']==(1 if n<=50 else 2),'Key page mismatch')
    check(correct==p['key_answer_zero_based']==v['supplied_answer_index']==v['mirror_answer_index'],'Conflicting key entries')
    e=r['answer_key_evidence']
    direct=v['publisher_viewer_agrees'] is True
    if direct:
        check(v['publisher_answer_index']==correct and e['status']=='official_publisher_viewer_agreed' and e['publisher_entry']==str(correct+1),'Direct viewer disagreement')
    else:
        check(v['publisher_viewer_agrees'] is None and e['status']=='supplied_and_public_mirror_agree_publisher_viewer_not_located','Unexpected publisher assertion')
    check(e['binary_hash_authenticated'] is False,'Unsubstantiated publisher binary signature')
    check_text(r)
    return page,direct,correct

def prepare(z,batch):
    text=read_member(z,f'SpardhaAI-PYQ-private-batch-{batch}.json')
    image=read_member(z,f'SpardhaAI-PYQ-private-diagrams-batch-{batch}.json')
    inventory=index(read_member(z,'paired-paper-inventory.json'),number='number')
    viewers=index(read_member(z,'mpsc-publisher-viewer-reconciliation.json')['records'])
    texts=index(text['records']);images=index(image['records'],'number')
    check(set(inventory)==set(viewers) and len(inventory)==700,'Expected seven complete Set A inventories')
    check(not(set(texts)&set(images)) and set(texts)|set(images)<set(inventory),'Incorrect publication inventory')
    candidates=[];manifest=[];counts=Counter();by_year={}
    hashes={};refs=set()
    for identity,p in sorted(inventory.items()):
        y,n=identity;v=viewers[identity]
        check(p['key_answer_zero_based']==v['supplied_answer_index']==v['mirror_answer_index'],'Inventory key disagreement')
        direct=v['publisher_viewer_agrees'] is True
        # Even the excluded key slots keep their status without providing
        # a student-facing answer or promoting them into the staging output.
        base={'year':y,'question_number':n,'status':p['status'],'publisher_viewer_agreed':direct,'source_file':p['source'],'page':p.get('page'),'key_source':p['key'],'owner_review_required':True,'publishable':False}
        if identity not in texts and identity not in images:
            check(p['status'] in ('cancelled','source_defect_pending'),'Missing expected source-matched record')
            counts[p['status']]+=1;manifest.append(base);continue
        diagram=identity in images;r=(images if diagram else texts)[identity]
        check(p['status']==(IMAGE_STATUS if diagram else TEXT_STATUS),'Inventory status mismatch')
        page,direct,correct=validate_record(r,identity,p,v,diagram)
        for path,digest in ((r['source_file'],r['paper_sha']),(r['key_source'],r['key_sha'])):
            check(hashes.setdefault(path,digest)==digest,'Inconsistent source SHA256')
        base.update({'paper_sha256':r['paper_sha'],'key_sha256':r['key_sha'],'key_page':r['key_page'],'suggested_answer_index':correct,'answer_key_evidence':r['answer_key_evidence']})
        tag='direct_viewer' if direct else 'mirror_only'
        ystats=by_year.setdefault(y,Counter());ystats[tag]+=1
        if diagram:
            name=r['image_path'];info=z.getinfo(name)
            check(name.startswith('diagrams/') and '..' not in Path(name).parts and info.file_size<=10_000_000,'Unsafe diagram member')
            check(sha(r['image_sha256']) and hashlib.sha256(z.read(info)).hexdigest()==r['image_sha256'],'Diagram digest mismatch')
            check(r['requires_diagram'] is True and r['image_visual_checked'] is True,'Diagram review flags missing')
            base.update(image_path=name,image_sha256=r['image_sha256'],staging_status='held_diagram_requires_image_support')
            counts['diagram_held']+=1;ystats['diagram_held']+=1
        else:
            ref=r['fingerprint'];check(sha(ref) and ref not in refs,'Duplicate or invalid text fingerprint');refs.add(ref)
            options=r['options'];check(isinstance(options,list) and len(options)==4 and all(isinstance(o,str) and 0<len(o)<=2000 for o in options),'Invalid combined options')
            check(len({o.strip().casefold() for o in options})==4,'Duplicate combined options')
            note=(f'PRIVATE candidate only; MPSC {y} Set A Q{n}; paper p{page}; key p{r["key_page"]}; '
                +('official viewer entry agreed (binary not authenticated).' if direct else 'supplied/mirror key agreed; direct publisher not located.')
                +' Owner must review source, text and answer. Never publish automatically.')
            candidate={'source':r['source_file'],'page':page,'number':n,'reference_id':ref,'question':r['en'],
                       'raw_bilingual_question':r['en']+'\n'+r['mr'],'options':options,
                       'suggested_answer_index':correct,'note':note}
            check(len(candidate['source'])<=500 and len(note)<=500,'Staging schema length exceeded')
            candidates.append(candidate);base.update(reference_id=ref,staging_status='private_candidate_only')
            counts['text_candidates']+=1;counts['text_'+tag]+=1;ystats['text_candidates']+=1
        manifest.append(base)
    counts['inventory_slots']=len(inventory);counts['publication_records']=0
    return candidates,{'status':'private_staging_only_owner_review_required','summary':dict(counts),'by_year':{k:dict(v) for k,v in by_year.items()},'records':manifest}

def export(checkpoint,output):
    output=Path(output);check(not output.exists(),'Output already exists; choose a new destination')
    match=re.fullmatch(r'SpardhaAI-batch(\d+)-checkpoint\.zip',Path(checkpoint).name)
    check(match is not None,'Supply a numbered Workbench checkpoint ZIP')
    with zipfile.ZipFile(checkpoint) as z:
        check(len(z.namelist())==len(set(z.namelist())),'Duplicate archive paths')
        candidates,manifest=prepare(z,match.group(1))
    output.mkdir(parents=True)
    for i in range(0,len(candidates),50):
        (output/f'candidate-batch-{1+i//50:02}.json').write_text(json.dumps({'candidates':candidates[i:i+50]},ensure_ascii=False,indent=2),'utf8')
    (output/'review-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
    print(json.dumps({'summary':manifest['summary'],'destination':str(output)},indent=2))
    return manifest

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkpoint',type=Path);parser.add_argument('output',type=Path)
    args=parser.parse_args()
    export(args.checkpoint,args.output)

if __name__=='__main__':main()
