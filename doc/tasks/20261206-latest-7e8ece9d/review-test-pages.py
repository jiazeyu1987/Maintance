"""Record agent review of the two individually inspected ten-event receipts."""
import hashlib,json,sys
from pathlib import Path
base=Path('C:/SpugHandoff/release/private/latest-7e8ece9d-20261206')
env=sys.argv[1] if len(sys.argv)>1 else 'test';assert env in ('test','prod')
base=base/('prod' if env=='prod' else 'test-retry1')
path=base/('pages-test/menu-page.private.json' if env=='test' else 'pages-prod-acceptance/menu-page.private.json')
raw=path.read_bytes();data=json.loads(raw)
assert data['releaseTag']=='2026-12-06-19-39-58'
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
result=dict(status='PASS_WITH_OBSERVATIONS',environment='test',releaseTag=data['releaseTag'],jobId=json.loads((base/'publish-test-submission.json').read_text('utf8'))['id'] if env=='test' else json.loads((base/'promote-submission.json').read_text('utf8'))['id'],packageSha256='aaf122a80d92ce005e9b878737a76b19b08ed12f2070031f185aeca3bdfbfbc4',entry='http://172.30.30.58:8081',scriptSha256=hashlib.sha256((path.parent/'menu-page-check.cjs').read_bytes()).hexdigest(),startedAt=data['startedAt'],endedAt=data['endedAt'],reviewer='Codex',receiptSha256=hashlib.sha256(raw).hexdigest(),checks=data['checks'],observations=sorted(reviews,key=lambda v:v['index']),blockers=[],scope='Nine required readonly real-UI acceptance checks only; no assertion of business write flows or failed external resources.',followupOwner='Existing external telemetry/avatar resource configuration owners; no fix included in release scope. Business write flows remain with application task scope.')
if env=='prod':result.update(environment='prod',jobId=json.loads((base/'promote-submission.json').read_text('utf8'))['id'],entry='http://172.30.30.57:38084')
(base/(env+'-page-review.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(dict(status=result['status'],checks=len(data['checks']),reviewed=len(reviews))))
