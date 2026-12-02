import json,sqlite3,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-20261202'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    j=json.loads(db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')='JOB-95ecb3f957'").fetchone()[0])
assert j['releaseTag']=='2026-12-02-22-39-51'
operations=[o for o in j.get('remoteOperations',[]) if o['action']=='deploy']
assert len(operations)==1 and operations[0]['env']=='test'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime
r=Runtime(json.loads((root/'executor.private.json').read_text(encoding='utf-8')))
assert r.profile('test')['host']=='172.30.30.58'
assert not j.get('runtimeStagingRoots'), 'Review actual job staging binding before inspection'
v=r.call('test','inspect-operation',originalOperationId=operations[0]['operationId'],originalJobId=j['id'])
(out/'remote-deployment.json').write_text(json.dumps(v,indent=2),encoding='utf-8')
print(json.dumps({k:v.get(k) for k in ('operationId','jobId','status','worker','action','startedAt','finishedAt','errorType')}))
if v.get('result'):print('RESULT_KEYS',list(v['result'].keys()))
