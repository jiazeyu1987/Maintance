"""Observe existing jobs and bound local process identities, never resubmit."""
import json
from pathlib import Path
import psutil
import sys

root=Path('C:/SpugHandoff/release');private=root/'private/validated-test-prod-20261207'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
state=read_state(root/'state/state.sqlite3')
job=next(j for j in state['jobs'] if j['id']==sys.argv[1])
(private/('job-'+job['id']+'.private.json')).write_text(json.dumps(job,ensure_ascii=False),encoding='utf-8')
report={k:job.get(k) for k in ('id','status','action','releaseTag','currentStep','error','finishedAt')}
report['latestLogs']=job.get('logs',[])[-2:]
if isinstance(job.get('result'),dict) and 'checks' in job['result']:
    report['checks']=[dict(id=c.get('id'),status=c.get('status'),detail=c.get('detail') if c.get('status')=='failed' else None) for c in job['result']['checks']]
process=psutil.Process(66224)
assert process.create_time()==1796635286.079358
report['executorLive']=True
report['executorCpuSeconds']=sum(process.cpu_times()[:2])
report['latestBuildTimings']=job.get('buildTimings',[])[-2:]
cleanup=job.get('buildWorktreeCleanup') or {}
report['cleanup']={k:cleanup.get(k) for k in ('status','sourceVerified','phase','operationId') if k in cleanup}
report['children']=[dict(pid=p.pid,name=p.name(),created=p.create_time(),cpuSeconds=sum(p.cpu_times()[:2])) for p in process.children(recursive=True)]
print(json.dumps(report,ensure_ascii=False))
