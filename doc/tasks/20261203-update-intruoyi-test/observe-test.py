"""Observe the explicitly authorized test target with isolated committed tools."""
import datetime
import hashlib
import json
import sqlite3
import sys
from pathlib import Path
import psutil

root=Path('C:/SpugHandoff/release')
maintenance=root/'mt-test-1203'
sys.path[:0]=[str(maintenance),str(maintenance/'ops/spug/release-center')]
from intruoyi_runtime import Runtime
config=json.loads((root/'executor.private.json').read_text(encoding='utf-8'))
runtime=Runtime(config)
assert runtime.profile('test')['host']=='172.30.30.58'
out=root/'private/update-test-20261203'
out.mkdir(exist_ok=True)
result=runtime.observe('test')
(out/'initial-test-observation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
safe={k:result.get(k) for k in ('releaseTag','backendHealth','frontendHttpStatus','maintenance','runtimeOpeningPending','images','schemaSha256','ledgerSha256')}
safe['observedAt']=datetime.datetime.now(datetime.timezone.utc).isoformat()
print('TEST',json.dumps(safe))
processes=[]
for proc in psutil.process_iter(['pid','name','create_time']):
    try:
        argv=proc.cmdline()
        if proc.info['name'].lower().startswith('python') and any(a.endswith('executor.py') for a in argv):
            processes.append(dict(pid=proc.pid,created=proc.create_time(),cwd=proc.cwd(),entry=next(a for a in argv if a.endswith('executor.py')),children=[dict(pid=c.pid,name=c.name()) for c in proc.children(recursive=True)]))
    except (psutil.NoSuchProcess,psutil.AccessDenied):
        continue
print('EXECUTORS',json.dumps(processes))
comparison={}
for relative in ['intruoyi_build.py','intruoyi_runtime.py','intruoyi_runtime_agent.py','intruoyi_recovery_agent.py','executor.py','build_worktree_cleanup.py']:
    p=maintenance/'ops/spug/release-center'/relative
    stable=root/'source/ops/spug/release-center'/relative
    comparison[relative]=dict(committed=hashlib.sha256(p.read_bytes()).hexdigest(),installed=hashlib.sha256(stable.read_bytes()).hexdigest(),equal=p.read_bytes()==stable.read_bytes())
print('SOURCE_COMPARISON',json.dumps(comparison))
(Path(__file__).parent/'initial-observation.json').write_text(json.dumps(dict(test=safe,executors=processes,sourceComparison=comparison),indent=2),encoding='utf-8')
