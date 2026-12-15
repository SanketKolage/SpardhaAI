"""Anonymous, read-only release smoke check. Never creates accounts or orders."""
import argparse
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

PUBLIC = ('/', '/pricing', '/policies')
PRIVATE = ('/api/me','/api/questions','/api/analytics','/api/plan','/api/admin/overview','/api/admin/operations','/api/billing/status')

def fetch(base, path):
    req = Request(base.rstrip('/')+path, headers={'User-Agent':'SpardhaAI-release-smoke/1.0','Accept':'application/json, text/html'})
    try:
        response = urlopen(req, timeout=90)
    except HTTPError as err:
        response = err
    with response:
        return response.status, dict((k.lower(),v) for k,v in response.headers.items()), response.read(4_000_000)

def check(base, expected, get=fetch):
    issues = []
    def require(ok, desc):
        if not ok: issues.append(desc)
    status, headers, body = get(base,'/api/health')
    require(status == 200,'health HTTP 200')
    require(headers.get('cache-control') == 'no-store','health no-store')
    try:
        health = json.loads(body)
        require(health.get('status') == 'ok','database health')
        require(health.get('release') == expected,'expected deployed release')
        require(health.get('payment_mode') in ('test_only','live_checkout_paused'),'checkout remains test or paused')
    except (ValueError,AttributeError):
        issues.append('health response is not a valid JSON object')
    status, _, body = get(base,'/api/openapi.json')
    try:
        require(status == 200 and json.loads(body)['info']['version'] == expected,'OpenAPI release matches')
    except (ValueError,KeyError,TypeError):
        issues.append('OpenAPI response invalid')
    for path in PUBLIC:
        status, headers, body = get(base,path)
        require(status == 200 and 'text/html' in headers.get('content-type',''),path+' HTML HTTP 200')
        require(headers.get('x-content-type-options') == 'nosniff',path+' nosniff')
        require("frame-ancestors 'none'" in headers.get('content-security-policy',''),path+' frame protection')
    for path in PRIVATE:
        status, headers, _ = get(base,path)
        require(status in (401,403),path+' denied to anonymous request')
        require(headers.get('cache-control') == 'no-store',path+' no-store')
    return issues

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base_url')
    parser.add_argument('--release',required=True)
    args=parser.parse_args()
    u=urlsplit(args.base_url)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.path not in ('','/') or u.query or u.fragment:
        parser.error('Specify only the HTTPS origin (no credentials or paths)')
    try: issues=check(args.base_url,args.release)
    except (OSError,ValueError) as exc:
        print('NOT VERIFIED:',type(exc).__name__);return 2
    for issue in issues: print('FAIL:',issue)
    if not issues: print('PASS: health, version, checkout safety, public pages, headers, anonymous access denial')
    return int(bool(issues))

if __name__=='__main__':
    raise SystemExit(main())
