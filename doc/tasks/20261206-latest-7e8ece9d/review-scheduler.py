"""Record review only after the agent has inspected the actual event receipt."""
import json,hashlib,sys
from pathlib import Path
task=Path(__file__).resolve().parent;base=Path('C:/SpugHandoff/release/private/latest-7e8ece9d-20261206')
env,mode=sys.argv[1:3];assert env in ('test','prod') and mode in ('pause','restore')
base=base/('test-retry1' if env=='test' else 'prod')
p=base/f'scheduler-control-startupfix-{env}-{mode}.private.json';raw=p.read_bytes();data=json.loads(raw)
assert data['releaseTag']=='2026-12-06-19-39-58' and data['environment']==env
assert len(data['checks'])==4 and all(c['status']=='PASS' for c in data['checks']) and not data.get('error')
events=data['observations'];assert len(events)==7
assert [e['kind'] for e in events]==['requestfailed','console','interception','requestfailed','console','http','console']
groups=[([0,1],'hm.baidu.com','External analytics unavailable; required scheduler requests passed.'),([2,3,4],'/admin-api/workbench/context','Predeclared readonly POST boundary; scheduler status changes are separately authorized and verified.'),([5,6],'/user/avatar/20251220/blob_1766215463801.jpg','External decorative avatar 502; scheduler controls and readback passed.')]
reviews=[]
for indices,needle,reason in groups:
 for i in indices:
  assert needle in json.dumps(events[i]);reviews.append(dict(index=i,classification='nonblocking-observation',reason=reason))
audit=json.loads((base/f'scheduler-{env}-audit-20261206.private.json').read_text('utf8'))
enabled={j['id'] for j in audit['originalJobs'] if j['status']==1}
assert audit['releaseTag']==data['releaseTag'] and set(audit['changed'])==enabled and not audit.get('intent')
if mode=='restore':
 assert set(audit['restored'])==enabled
 before={j['id']:j['status'] for j in data['originalJobs']}
 assert all(before[j['id']]==(2 if j['id'] in enabled else j['status']) for j in audit['originalJobs'])
else:assert not audit['restored']
result=dict(status='PASS_WITH_OBSERVATIONS',releaseTag=data['releaseTag'],environment=env,mode=mode,ids=sorted(enabled),receiptSha256=hashlib.sha256(raw).hexdigest(),checks=data['checks'],observations=reviews,blockers=[])
(task/f'{env}-scheduler-{mode}-review.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(dict(status=result['status'],environment=env,mode=mode,count=len(enabled))))
