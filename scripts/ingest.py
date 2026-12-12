import argparse, zipfile, fitz, sqlite3, re, hashlib, subprocess, unicodedata
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('archive');p.add_argument('--db',default='pyq.sqlite');p.add_argument('--limit',type=int,default=20);p.add_argument('--ocr',action='store_true');a=p.parse_args()
c=sqlite3.connect(a.db);c.executescript('''CREATE TABLE IF NOT EXISTS papers(id TEXT PRIMARY KEY,path TEXT,exam TEXT,year TEXT,kind TEXT,pages INTEGER);CREATE TABLE IF NOT EXISTS pages(paper_id TEXT,page INTEGER,text TEXT,method TEXT,PRIMARY KEY(paper_id,page));''')
def usable(t):
 return len(t.strip())>40 and sum(ch.isprintable() or ch.isspace() for ch in t)/max(1,len(t))>.97 and sum(ch.isalpha() for ch in t)>20
with zipfile.ZipFile(a.archive) as z:
 names=sorted((n for n in z.namelist() if n.lower().endswith('.pdf')),key=lambda n:('MPSC' not in n,n))
 for n in names:
  k=hashlib.sha256(n.encode()).hexdigest(); y=re.search(r'20\d{2}',Path(n).name); kind='key' if re.search(r'answer key|final key',n,re.I) else 'paper'
  if not c.execute('SELECT 1 FROM papers WHERE id=?',(k,)).fetchone():
   with fitz.open(stream=z.read(n),filetype='pdf') as d:c.execute('INSERT INTO papers VALUES(?,?,?,?,?,?)',(k,n,'MPSC' if 'MPSC' in n else 'Talathi',y.group() if y else None,kind,len(d)));c.commit()
 remaining=a.limit
 for k,n,count in c.execute('SELECT id,path,pages FROM papers ORDER BY exam,year DESC').fetchall():
  if remaining<=0:break
  with fitz.open(stream=z.read(n),filetype='pdf') as d:
   for i in range(count):
    old=c.execute('SELECT method FROM pages WHERE paper_id=? AND page=?',(k,i+1)).fetchone()
    if old and (old[0]!='needs_ocr' or not a.ocr):continue
    t=d[i].get_text(); method='text'
    if not usable(t) or ('Talathi' in n and sum('\u0900'<=ch<='\u097f' for ch in t)==0):
     method='needs_ocr';t=''
     if a.ocr:
      try:
       img=d[i].get_pixmap(matrix=fitz.Matrix(2.5,2.5)).tobytes('png');r=subprocess.run(['tesseract','stdin','stdout','-l','mar+eng','--psm','3'],input=img,capture_output=True,timeout=40,check=True);t=r.stdout.decode('utf-8');method='ocr_review'
      except (subprocess.SubprocessError,UnicodeError):pass
    c.execute('INSERT OR REPLACE INTO pages VALUES(?,?,?,?)',(k,i+1,unicodedata.normalize('NFC',t),method));c.commit();remaining-=1
    if remaining<=0:break
print('Papers:',c.execute('SELECT count(*) FROM papers').fetchone()[0]);print('Page states:',c.execute('SELECT method,count(*) FROM pages GROUP BY method').fetchall());print('Total pages:',c.execute('SELECT sum(pages) FROM papers').fetchone()[0])
