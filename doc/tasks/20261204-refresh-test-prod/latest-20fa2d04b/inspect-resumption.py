import json,sys,sqlite3,psutil
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-prod-20261204/latest-20fa2d04b';out.mkdir(exist_ok=True)
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime
assert psutil.Process(68024).create_time()==1796215283.485823
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
 state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
jobs=state['jobs'];active=[j['id'] for j in jobs if j['status'] in ('running','queued') or (j['status']=='interrupted' and not j.get('resolution'))]
assert not active,active
old=[j for j in jobs if j.get('releaseTag')=='2026-12-04-22-47-37' and j['action']=='publish-test']
assert len(old)==1 and old[0]['id']=='JOB-a511086a35' and old[0]['resolution']['decision']=='abandon'
assert next(j for j in jobs if j['id']=='JOB-e64e13c204')['status']=='succeeded'
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')))
o=r.observe('test')
assert o['releaseTag']=='2026-12-04-10-07-17' and o['backendHealth']['status']=='UP' and o['frontendHttpStatus']==200
assert not o['maintenance'] and not o.get('runtimeOpeningPending') and not o.get('backupSourceBindingPending')
receipt=json.loads((out.parent/'repaired-7e48ceecbf0a/scheduler-test-audit-20261204.private.json').read_text('utf8'))
assert not receipt.get('intent') and not receipt['restored'] and len(receipt['changed'])==8
(out/'resumption.private.json').write_text(json.dumps({'observation':o,'activeJobs':active,'oldPublishJobs':[j['id'] for j in old],'schedulerReceipt':receipt},indent=2),encoding='utf8')
print(json.dumps({'activeJobs':active,'oldPublishRetried':False,'testVersion':o['releaseTag'],'backendHealth':o['backendHealth'],'frontendHttpStatus':o['frontendHttpStatus'],'restoreSchedulers':receipt['changed']}))
