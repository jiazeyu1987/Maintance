"""Record agent review of the two individually inspected ten-event receipts."""
import hashlib,json,sys
from pathlib import Path
base=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204/final-d7a029af8')
env=sys.argv[1] if len(sys.argv)>1 else 'test';assert env in ('test','prod')
if env=='prod':base=base/'prod'
path=base/('pages-test/menu-page.private.json' if env=='test' else 'pages-prod-acceptance/menu-page.private.json')
raw=path.read_bytes();data=json.loads(raw)
assert data['releaseTag']=='2026-12-05-02-19-52'
assert data['environment']==env
assert len(data['checks'])==9 and all(c['status']=='PASS' for c in data['checks'])
events=data['observations'];assert len(events)==10
assert [e['kind'] for e in events]==['requestfailed','console','interception','requestfailed','console','http','console','interception','requestfailed','console']
groups=[([0,1],'hm.baidu.com','External analytics connection closed; telemetry unavailable; required pages and login passed.'),
([2,3,4],'/admin-api/workbench/context','Predeclared readonly POST interception; context mutation and full business workbench outside acceptance scope.'),
([5,6],'/user/avatar/20251220/blob_1766215463801.jpg','External decorative avatar returned 502; image remains unavailable; required menus/data/version unaffected.'),
([7,8,9],'/admin-api/dcc/electronic-signature-authorizations/my-image/initialize-default','Predeclared readonly signature initialization POST interception; settings navigation passed; signature creation/signing not accepted here.')]
reviews=[]
for indices,needle,reason in groups:
 for i in indices:
  assert needle in json.dumps(events[i])
  reviews.append(dict(index=i,event=events[i],classification='nonblocking-observation',reason=reason))
result=dict(status='PASS_WITH_OBSERVATIONS',environment='test',releaseTag=data['releaseTag'],jobId='JOB-06942aa0d3',packageSha256='e3aa91a323ffbe3dfe1b45e72a8ac754a8c2c311a7486caf8f515bc3f5ee3a01',entry='http://172.30.30.58:8081',scriptSha256=hashlib.sha256((path.parent/'menu-page-check.cjs').read_bytes()).hexdigest(),startedAt=data['startedAt'],endedAt=data['endedAt'],reviewer='Codex',receiptSha256=hashlib.sha256(raw).hexdigest(),checks=data['checks'],observations=sorted(reviews,key=lambda v:v['index']),blockers=[],scope='Nine required readonly real-UI acceptance checks only; no assertion of business write flows or failed external resources.',followupOwner='Existing external telemetry/avatar resource configuration owners; no fix included in release scope. Business write flows remain with application task scope.')
if env=='prod':result.update(environment='prod',jobId='JOB-2bd2352b14',entry='http://172.30.30.57:38084')
(base/(env+'-page-review.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(dict(status=result['status'],checks=len(data['checks']),reviewed=len(reviews))))
