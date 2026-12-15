import csv
import json
from pathlib import Path
from scripts.recovery_compare import TABLES, compare, read_snapshot
from scripts.production_smoke import check

def test_snapshot_comparison(tmp_path):
    source = {table: (0, 'a'*64) for table in TABLES}
    recovery = source.copy()
    assert compare(source,recovery)==[]
    recovery['questions']=(1,'b'*64)
    assert compare(source,recovery)==['questions']
    p=tmp_path/'source.csv'
    with p.open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['table_name','row_count','content_digest'])
        for name,(count,digest) in source.items():w.writerow([name,count,digest])
    assert read_snapshot(p)==source
    p.write_text('table_name,row_count,content_digest\nquestions,0,'+'a'*64+'\n')
    try:read_snapshot(p)
    except ValueError:pass
    else:raise AssertionError('incomplete snapshot accepted')

def test_smoke_pass_and_failure():
    safe={'cache-control':'no-store','content-type':'text/html','x-content-type-options':'nosniff','content-security-policy':"frame-ancestors 'none'"}
    def mock(base,path):
        if path=='/api/health':return 200,safe,json.dumps({'status':'ok','release':'0.14.6','payment_mode':'test_only'}).encode()
        if path=='/api/openapi.json':return 200,safe,b'{"info":{"version":"0.14.6"}}'
        if path.startswith('/api/'):return 401,safe,b''
        return 200,safe,b'<html>'
    assert check('https://example.test','0.14.6',mock)==[]
    assert 'expected deployed release' in check('https://example.test','0.14.7',mock)
    def bad(base,path):
        if path=='/api/admin/overview':return 200,safe,b'{}'
        return mock(base,path)
    assert '/api/admin/overview denied to anonymous request' in check('https://example.test','0.14.6',bad)
