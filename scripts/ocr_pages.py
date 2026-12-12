"""Resumable prioritized OCR. Install PyMuPDF and Tesseract mar+eng first."""
import sqlite3,zipfile,fitz,subprocess,os,concurrent.futures,argparse,unicodedata
p=argparse.ArgumentParser();p.add_argument('archive');p.add_argument('db');p.add_argument('--exam',choices=['MPSC','Talathi'],default='MPSC');p.add_argument('--workers',type=int,default=4);p.add_argument('--limit',type=int,default=10000);a=p.parse_args()
archive=a.archive;c=sqlite3.connect(a.db)
rows=c.execute("SELECT paper_id,path,page FROM pages JOIN papers ON papers.id=paper_id WHERE method='needs_ocr' AND exam=? ORDER BY year DESC,page LIMIT ?",(a.exam,a.limit)).fetchall()
def work(row):
    k,path,i=row
    try:
        with zipfile.ZipFile(archive) as z,fitz.open(stream=z.read(path),filetype='pdf') as d:
            img=d[i-1].get_pixmap(matrix=fitz.Matrix(2,2)).tobytes('png')
        r=subprocess.run(['tesseract','stdin','stdout','-l','mar+eng','--psm','3'],input=img,capture_output=True,timeout=60,check=True,env=dict(os.environ,OMP_THREAD_LIMIT='1'))
        return k,i,unicodedata.normalize('NFC',r.stdout.decode('utf-8'))
    except Exception:return k,i,''
print('Pages queued',len(rows),flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=max(1,min(12,a.workers))) as pool:
    for j,(k,i,t) in enumerate(pool.map(work,rows),1):
        if len(t.strip())>20:c.execute("UPDATE pages SET method='ocr_review',text=? WHERE paper_id=? AND page=?",(t,k,i));c.commit()
        if j%10==0:print('processed',j,'/',len(rows),flush=True)
print(c.execute("select method,count(*) from pages join papers on paper_id=id where exam=? group by method",(a.exam,)).fetchall(),flush=True)
