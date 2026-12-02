import json,hashlib,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-20261202'
mode=sys.argv[1] if len(sys.argv)>1 else 'pause'
assert mode in ('pause','restore')
raw=out/('scheduler-control-startupfix-test-'+mode+'.private.json')
v=json.loads(raw.read_text(encoding='utf-8'))
assert v['releaseTag']=='2026-12-02-22-39-51' and v['environment']=='test'
assert not v.get('error') and len(v['checks'])==4 and all(c['status']=='PASS' for c in v['checks'])
events=v['observations'];assert [x['kind'] for x in events]==['requestfailed','console','interception','requestfailed','console','http','console']
assert events[0]['path']=='https://hm.baidu.com/hm.js' and events[0]['error']=='net::ERR_CONNECTION_CLOSED'
assert events[2]['path']=='/admin-api/workbench/context' and events[2]['method']=='POST'
assert events[5]['path']=='/user/avatar/20251220/blob_1766215463801.jpg' and events[5]['status']==502
notes=[
 'External analytics script connection closed; verified real authentication, scheduler inventory and all eight exact changes passed; analytics is outside scheduler acceptance.',
 'Console companion of event0, same hm.js connection; same verified scope and impact.',
 'Predeclared POST boundary blocked workbench context; scheduler path does not require workbench context; inventory36 and eight exact status readbacks passed.',
 'Requestfailed companion of event2, validator block; no scheduler request blocked.',
 'Console companion of event2; no scheduler request blocked.',
 'Existing user avatar image returned502 from external test.yudao.iocoder.cn; identity came from authenticated permission response; visible scheduler controls and every intended action passed. Cosmetic avatar only, not business-data verification.',
 'Console companion of event5, same avatar resource502; all required scheduler checks passed.'
]
manifest=root/'state/packages'/v['releaseTag']/'manifest.json'
review=dict(environment='test',releaseTag=v['releaseTag'],jobId='JOB-c3c88a210c',scope='Predeployment scheduler pause only; no workbench acceptance',status='PASS_WITH_OBSERVATIONS',reviewer='Codex',rawEvidence=str(raw),rawSha256=hashlib.sha256(raw.read_bytes()).hexdigest(),manifestSha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),startedAt=v['startedAt'],endedAt=v['endedAt'],checks=v['checks'],observations=[dict(eventIndex=i,kind=e['kind'],disposition='nonblocking',assessment=notes[i],owner='External analytics/avatar resource owner or verification boundary; unresolved observations retained') for i,e in enumerate(events)])
review['scope']='Exact original eight scheduler '+mode+' actions only; no workbench acceptance'
if mode=='restore':review['jobId']='JOB-95ecb3f957'
(out/('scheduler-test-'+mode+'.review.json')).write_text(json.dumps(review,indent=2),encoding='utf-8')
print(json.dumps(dict(status=review['status'],reviewedEvents=len(events),checks=len(v['checks']))))
