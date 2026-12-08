import json
from pathlib import Path
import sys

root=Path('C:/SpugHandoff/release');base=root/'private/final-test-prod-20261208'
env=sys.argv[1];assert env in ('test','prod');out=base if env=='test' else base/'prod/events-attempt'
submission=json.loads((out/('publish-test-submission.json' if env=='test' else 'promote-submission.json')).read_text('utf-8'))
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime
from state_store import read_state
state=read_state(root/'state/state.sqlite3');job=next(j for j in state['jobs'] if j['id']==submission['id'])
runtime=Runtime(json.loads((root/'executor.private.json').read_text('utf-8-sig')))
runtime.operation_context.binding=(job,lambda:None)
assert runtime.profile(env)['host']=={'test':'172.30.30.58','prod':'172.30.30.57'}[env]
operations=[o for o in job.get('remoteOperations',[]) if o['action']=='deploy' and o['env']==env]
assert len(operations)==1
value=runtime.call(env,'inspect-operation',originalOperationId=operations[0]['operationId'],originalJobId=job['id'])
(out/'remote-deploy-observation.private.json').write_text(json.dumps(value,indent=2),encoding='utf-8')
print(json.dumps({k:value.get(k) for k in ('operationId','jobId','status','worker','phase','step','error','pid')}))
