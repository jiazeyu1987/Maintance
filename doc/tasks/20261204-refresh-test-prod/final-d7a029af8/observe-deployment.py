import json,sqlite3,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');base=root/'private/refresh-test-prod-20261204/final-d7a029af8'
env=sys.argv[1];assert env in ('test','prod')
out=base if env=='test' else base/'prod'
submission=json.loads((out/('publish-test-submission.json' if env=='test' else 'promote-submission.json')).read_text('utf8'))
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    job=json.loads(db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(submission['id'],)).fetchone()[0])
runtime=Runtime(json.loads((root/'executor.private.json').read_text('utf8')))
runtime.operation_context.binding=(job,lambda:None)
assert runtime.profile(env)['host']=={'test':'172.30.30.58','prod':'172.30.30.57'}[env]
operations=[o for o in job.get('remoteOperations',[]) if o['action']=='deploy' and o['env']==env]
assert len(operations)==1
value=runtime.call(env,'inspect-operation',originalOperationId=operations[0]['operationId'],originalJobId=job['id'])
(out/'remote-deploy-observation.json').write_text(json.dumps(value,indent=2),encoding='utf8')
print(json.dumps({k:value.get(k) for k in ('operationId','jobId','status','worker','phase','step','error','pid')}))
