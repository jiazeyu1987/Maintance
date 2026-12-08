"""Read-only non-secret discovery; historical PIDs are not trusted."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import psutil

task=Path(__file__).resolve().parent
root=Path('C:/SpugHandoff/release')
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
state=read_state(Path(config['stateDir'])/'state.sqlite3')
app=Path(config['repo']).resolve()
def git(*args):
    return subprocess.check_output(['git','-C',str(app),*args]).decode('utf-8').strip()
listeners=[c for c in psutil.net_connections(kind='tcp') if c.status=='LISTEN' and c.laddr.port==config['port']]
assert len({c.pid for c in listeners})==1, 'Executor listener identity ambiguous'
process=psutil.Process(listeners[0].pid)
command=process.cmdline()
assert any('intruoyi' in a.lower() or 'executor' in a.lower() for a in command), 'Unexpected listener'
active=[{k:j.get(k) for k in ('id','action','status','releaseTag','currentStep')} for j in state['jobs']
        if j['status'] in ('running','queued') or (j['status']=='interrupted' and not j.get('resolution'))]
modules=['intruoyi_build.py','parallel_test_build.py','build_pipelines.py','build_resources.py','build_processes.py']
module_pins={name:hashlib.sha256((root/'source/ops/spug/release-center'/name).read_bytes()).hexdigest()
             if (root/'source/ops/spug/release-center'/name).is_file() else None for name in modules}
result=dict(repo=str(app),branch=git('branch','--show-current'),head=git('rev-parse','HEAD'),
            tracking=git('rev-parse','origin/int_main'),dirtyCount=len(git('status','--porcelain').splitlines()),
            executor=dict(pid=process.pid,createTime=process.create_time(),cwd=process.cwd(),executable=process.exe(),port=config['port']),
            stateDir=config['stateDir'],jobs=len(state['jobs']),active=active,installedModules=module_pins,
            configuredParallelResources=config.get('parallelBuildResources'),
            environments={k:{name:state['environments'][k].get(name) for name in ('releaseTag','backendHealth','frontendHttpStatus')}
                          for k in ('test','prod')},
            availableMemoryMiB=psutil.virtual_memory().available//1024**2,cpuCount=psutil.cpu_count())
(task/'local-baseline.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
