import json,hashlib
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-20261202';pages=out/'pages-test'
raw=pages/'menu-page.private.json';v=json.loads(raw.read_text(encoding='utf-8'))
assert v['releaseTag']=='2026-12-02-22-39-51' and not v.get('error')
expected=['real-login','menu-navigation-and-real-data','process-navigation-grouping','loss-reason-navigation-grouping','operation-log-navigation-and-real-data','certificate-download-audit-navigation-and-read','tenant-common-permissions-read-only','profile-signature-settings-read-only','page-version-and-changelog']
assert [c['name'] for c in v['checks']]==expected and all(c['status']=='PASS' for c in v['checks'])
events=v['observations'];assert len(events)==10
assert [x['kind'] for x in events]==['requestfailed','console','interception','requestfailed','console','http','console','interception','requestfailed','console']
assert events[0]['path']=='https://hm.baidu.com/hm.js'
assert events[2]['path']=='/admin-api/workbench/context' and events[2]['method']=='POST'
assert events[5]['path']=='/user/avatar/20251220/blob_1766215463801.jpg' and events[5]['status']==502
assert events[7]['path']=='/admin-api/dcc/electronic-signature-authorizations/my-image/initialize-default' and events[7]['method']=='POST'
assessments={0:'External analytics connection closed; actual login and all nine required checks passed. Tracking is not a required functional resource.',1:'Console companion of analytics event0.',2:'Validator predeclared write boundary blocked workbench context POST. Workbench acceptance was excluded in advance; all listed GET/navigation checks passed.',3:'Requestfailed companion of validator block event2.',4:'Console companion of validator block event2.',5:'External user avatar502; authenticated identity response and actual navigation passed. Cosmetic resource remains unresolved.',6:'Console companion of avatar event5.',7:'Validator predeclared write boundary blocked signature-image auto-initialization POST. Screenshot visibly retains Network Error in separate image pane. Fixed source SignatureGovernanceMySignaturePane.vue loadMySignatureImage calls initializeMyDefaultSignatureImage and renders caught error. Required credential-settings GET and independent .signature-credentials controls passed. Image initialization/upload/activation and full signature business flow are explicitly NOT verified; no image or business data created.',8:'Requestfailed companion of validator block event7; image pane remains unverified, credential-settings read unaffected.',9:'Console companion of validator block event7; same scope limitation.'}
pin=json.loads(Path(__file__).with_name('verification-page-final-pin.json').read_text(encoding='utf-8'))
assert hashlib.sha256((pages/'menu-page-check.cjs').read_bytes()).hexdigest()==pin['sha256']
report=dict(environment='test',releaseTag=v['releaseTag'],jobId='JOB-95ecb3f957',status='PASS_WITH_OBSERVATIONS',reviewer='Codex',scope='Nine predeclared readonly release-smoke checks only; no workbench, signature-image initialization, writing signatures, handover full lifecycle or physical printing acceptance.',startedAt=v['startedAt'],endedAt=v['endedAt'],scriptSha256=pin['sha256'],rawEvidence=str(raw),rawSha256=hashlib.sha256(raw.read_bytes()).hexdigest(),screenshot=str(pages/'menu-page.private.png'),checks=v['checks'],observations=[dict(eventIndex=i,kind=e['kind'],assessment=assessments[i],disposition='nonblocking',owner='External resource owner or verification write boundary; raw errors retained') for i,e in enumerate(events)],blockers=[])
(pages/'menu-page.review.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(dict(status=report['status'],checks=len(v['checks']),reviewedEvents=len(events))))
