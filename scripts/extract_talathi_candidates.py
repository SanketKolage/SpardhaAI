"""Strict candidate extraction; all results are drafts. Never treat the recorded key as verified."""
import sqlite3,re,json,argparse
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('db');parser.add_argument('output');args=parser.parse_args();c=sqlite3.connect(args.db)
out=[];seen=set()
for source,page,text in c.execute("select path,page,text from pages join papers on paper_id=id where exam='Talathi' and method in ('text','ocr_review')"):
 for block in re.split(r'(?m)^Q\.\s*(?=\d)',text)[1:]:
  m=re.match(r'(\d+)\s+([\s\S]+?)\nAns\s*\n([\s\S]+?)\nQuestion Type\s*:\s*MCQ',block)
  if not m:continue
  no,question,raw=m.groups();options=re.split(r'(?m)^\s*[1-4]\.\s*',raw.strip())[1:]
  if len(options)!=4 or any(not x.strip() for x in options):continue
  qid=re.search(r'Question ID\s*:\s*(\d+)',block);key=qid.group(1) if qid else source+no
  if key in seen:continue
  seen.add(key)
  chosen=re.search(r'Chosen Option\s*:\s*([1-4])\b',block);marks=re.search(r'Marks\s*:\s*(\d+(?:\.\d+)?)',block)
  suggested=int(chosen.group(1))-1 if chosen and marks and float(marks.group(1))>0 else None
  out.append(dict(source=source,page=page,number=int(no),question=question.strip(),options=[x.strip() for x in options],suggested_answer_index=suggested,verification='unverified',note='Positive marks are indicative only; verify against official key.'))
 chunks=re.split(r'(?m)^Reference ID:\s*\((\d+)\)\s*\n',text)
 for j in range(1,len(chunks)-1,2):
  key,block=chunks[j],chunks[j+1]
  m=re.match(r'([\s\S]+?)\nA\.\s*([\s\S]+?)\nB\.\s*([\s\S]+?)\nC\.\s*([\s\S]+?)\nD\.\s*([\s\S]+?)\nAnswer:\s*\n([A-D])\.',block)
  if not m or key in seen:continue
  q,*options,letter=m.groups()
  if len(q.strip())<8 or any(not x.strip() for x in options):continue
  seen.add(key)
  out.append(dict(source=source,page=page,reference_id=key,question=q.strip(),options=[x.strip() for x in options],suggested_answer_index='ABCD'.index(letter),verification='unverified',note='Answer letter as printed in source; legacy-font Marathi may be corrupted. Verify official key and transcription.'))
Path(args.output).write_text(json.dumps(out,ensure_ascii=False,indent=2))
print('Draft candidates',len(out),'indicative answers',sum(x['suggested_answer_index'] is not None for x in out))
