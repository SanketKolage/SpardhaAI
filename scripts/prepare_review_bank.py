"""Generate a private, digest-bound review package from the Workbench checkpoint.

Run offline. No network, database, or publish action. Catalog contains only
paper-question identity, status and hash, not transcribed questions or images.
"""
import argparse,base64,json,sys,zipfile,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.pyq_packet import CATALOG_VERSION,packet_digest,validate_packet,item_key,hash_bytes
from scripts.prepare_pyq_staging import prepare,read_member

def packets(checkpoint):
    match=re.fullmatch(r'SpardhaAI-batch(\d+)-checkpoint\.zip',Path(checkpoint).name)
    if not match:raise ValueError('Numbered checkpoint required')
    b=match.group(1)
    with zipfile.ZipFile(checkpoint) as z:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError('Duplicate ZIP members')
        # Existing offline preflight validates all 700 slots and evidence.
        _,manifest=prepare(z,b)
        text=read_member(z,f'SpardhaAI-PYQ-private-batch-{b}.json')['records']
        images=read_member(z,f'SpardhaAI-PYQ-private-diagrams-batch-{b}.json')['records']
        values=[]
        for r in [*text,*images]:
            diagram=None;is_image='image_path' in r
            if is_image:
                data=z.read(r['image_path'])
                if hash_bytes(data)!=r['image_sha256']:raise ValueError('Image mismatch')
                diagram={'sha256':r['image_sha256'],'alt_en':r['alt_en'],'alt_mr':r['alt_mr'],'png_b64':base64.b64encode(data).decode('ascii')}
            options=r.get('options') or [e if e==m else f'{e} / {m}' for e,m in zip(r['options_en'],r['options_mr'])]
            p={'year':r['year'],'number':r['number'] if is_image else r['question_number'],'booklet':'A',
               'exam':'Group B/C' if r['year']=='2023' else 'Group C','subject':r['subject'],'page':r['page'] if is_image else r['page_number'],
               'en':r['en'],'mr':r['mr'],'options_en':r['options_en'],'options_mr':r['options_mr'],'options':options,'correct':r['correct'],
               'paper':r['source_file'],'paper_sha':r['paper_sha'],'key':r['key_source'],'key_sha':r['key_sha'],'key_page':r['key_page'],'key_entry':r['key_entry'],
               'evidence_status':r['answer_key_evidence']['status'],'evidence_url':r['answer_key_evidence']['source_url'],'diagram':diagram}
            p['digest']=packet_digest(p);validate_packet(p);values.append(p)
    values.sort(key=lambda p:(p['year'],p['number']))
    if len(values)!=683 or len({item_key(p) for p in values})!=len(values):raise ValueError('Unexpected source-matched inventory')
    return values,manifest

def catalog_for(rows):
    return {'version':CATALOG_VERSION,'items':{item_key(r):[r['digest'],r['evidence_status'],'image' if r['diagram'] else 'text'] for r in rows}}
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('checkpoint',type=Path);ap.add_argument('output',type=Path)
    ap.add_argument('--catalog',type=Path,required=True,help='Private catalog path outside public source tree')
    ap.add_argument('--create-catalog',action='store_true',help='Maintainer-only: create new hash-only catalog; never overwrite.')
    a=ap.parse_args();rows,manifest=packets(a.checkpoint);expected=catalog_for(rows)
    if a.create_catalog:
        if a.catalog.exists():raise ValueError('Catalog exists; do not replace silently')
        a.catalog.parent.mkdir(parents=True,exist_ok=True);a.catalog.write_text(json.dumps(expected,ensure_ascii=False,separators=(',',':')),'utf8')
    else:
        if json.loads(a.catalog.read_text())!=expected:raise ValueError('Hash catalog mismatch; stop, do not stage')
    if a.output.exists():raise ValueError('Output already exists')
    a.output.mkdir(parents=True)
    # Keep request sizes predictable, including image-backed records.
    for i in range(0,len(rows),25):
        (a.output/f'review-bank-{1+i//25:02}.json').write_text(json.dumps({'catalog_version':CATALOG_VERSION,'records':rows[i:i+25]},ensure_ascii=False,separators=(',',':')),'utf8')
    (a.output/'review-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
    print(json.dumps({'private_records':len(rows),'image_records':sum(bool(r['diagram']) for r in rows),'direct_viewer':sum(r['evidence_status']=='official_publisher_viewer_agreed' for r in rows),'mirror_only':sum(r['evidence_status']!='official_publisher_viewer_agreed' for r in rows),'published':0,'batches':(len(rows)+24)//25},indent=2))
if __name__=='__main__':main()
