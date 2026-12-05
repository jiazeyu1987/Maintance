import json,sqlite3,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
out=root/'private/refresh-test-prod-20261204/repaired-7e48ceecbf0a'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    row=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",('JOB-a511086a35',)).fetchone()
job=json.loads(row[0])
runtime=Runtime(json.loads((root/'executor.private.json').read_text(encoding='utf-8')))
runtime.operation_context.binding=(job,lambda:None)
assert runtime.profile('test')['host']=='172.30.30.58'
operations=[o for o in job.get('remoteOperations',[]) if o['action']=='deploy' and o['env']=='test']
assert len(operations)==1
operation=operations[0]
value=runtime.call('test','inspect-operation',originalOperationId=operation['operationId'],originalJobId=job['id'])
(out/'remote-deploy-observation.json').write_text(json.dumps(value,indent=2),encoding='utf-8')
print(json.dumps({k:value.get(k) for k in ('operationId','jobId','status','worker','phase','step','error')}))
print('Receipt fields: '+','.join(value))
