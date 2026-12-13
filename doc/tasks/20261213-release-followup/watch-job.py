import json,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/latest-followup-1213'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
from intruoyi_runtime import Runtime
state=read_state(root/'state/state.sqlite3'); job=next(j for j in state['jobs'] if j['id']==sys.argv[1])
(out/(job['id']+'.private.json')).write_text(json.dumps(job),encoding='utf-8')
print(json.dumps({k:job.get(k) for k in ('id','action','status','releaseTag','error','finishedAt')},ensure_ascii=False))
print(json.dumps(job.get('logs',[])[-3:],ensure_ascii=False))
if job['action']=='build-release':
    print(json.dumps({'buildPipelines':{k:{a:v.get(a) for a in ('status','stage')} for k,v in job.get('buildPipelines',{}).items()},'worktree':job.get('buildWorktree'),'cleanup':job.get('cleanup')},ensure_ascii=False))
if len(sys.argv)>2 and sys.argv[2]=='remote':
    ops=[o for o in job.get('remoteOperations',[]) if o['action']=='deploy']
    if not ops:
        print(json.dumps({'deploymentOperation':'not-created','jobStatus':job['status']}))
        sys.exit(0)
    assert len(ops)==1
    op=ops[0];r=Runtime(json.loads((root/'executor.private.json').read_text('utf-8-sig')))
    r.operation_context.binding=(job,lambda:None)
    value=r.call(op['env'],'inspect-operation',originalOperationId=op['operationId'],originalJobId=job['id'])
    (out/(job['id']+'-remote.private.json')).write_text(json.dumps(value),encoding='utf-8')
    print(json.dumps({k:value.get(k) for k in ('operationId','jobId','status','worker','phase','error')}))
