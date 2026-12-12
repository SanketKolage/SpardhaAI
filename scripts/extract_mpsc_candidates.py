import sqlite3,re,json,argparse
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('db');parser.add_argument('output');args=parser.parse_args();c=sqlite3.connect(args.db);out=[]
for source,page,text in c.execute("select path,page,text from pages join papers on paper_id=id where exam='MPSC' and kind='paper' and method in ('text','ocr_review')"):
    blocks=re.split(r'(?m)^\s*(\d{1,3})\.\s+(?=\S)',text)
    for j in range(1,len(blocks)-1,2):
        n=int(blocks[j]);raw=blocks[j+1].strip()
        raw=re.split(r'(?im)^.*SPACE FOR ROUGH WORK.*$',raw)[0].strip()
        if not 1<=n<=100 or len(raw)<80:continue
        marker=re.findall(r'\(([1-4])\)',raw)
        if marker not in (list('12341234'),list('1234')):continue
        out.append(dict(source=source,page=page,number=n,raw_bilingual_question=raw,option_sequences=len(marker)//4,suggested_answer_index=None,verification='unverified',note='OCR draft; compare with paper and match final answer key booklet before approval.'))
Path(args.output).write_text(json.dumps(out,ensure_ascii=False,indent=2))
print('MPSC question block candidates:',len(out))
