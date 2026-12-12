"""Export a private staging JSON from the resumable extraction database; not a public question bank."""
import argparse,sqlite3,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('db');p.add_argument('output');a=p.parse_args()
c=sqlite3.connect(a.db);c.row_factory=sqlite3.Row
rows=c.execute('SELECT path AS source,exam,year,page,kind,method,text FROM pages JOIN papers ON paper_id=papers.id ORDER BY exam,year DESC,path,page')
Path(a.output).write_text(json.dumps([dict(r) for r in rows],ensure_ascii=False),encoding='utf-8')
