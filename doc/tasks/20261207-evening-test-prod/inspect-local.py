"""Inspect non-secret release inputs and current job identity."""
import json
from pathlib import Path
import subprocess
import sys
import psutil

root=Path('C:/SpugHandoff/release')
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
state=read_state(root/'state/state.sqlite3')
app=Path(config['repo'])
def git(*args):
    return subprocess.check_output(['git','-C',str(app),*args]).decode('utf-8').strip()
process=psutil.Process(66224)
assert process.create_time()==1796635286.079358
assert Path(process.cwd())==root/'source/ops/spug/release-center'
active=[{k:j.get(k) for k in ('id','action','status','releaseTag')} for j in state['jobs'] if j['status'] in ('running','queued') or (j['status']=='interrupted' and not j.get('resolution'))]
result=dict(repo=str(app),branch=git('branch','--show-current'),head=git('rev-parse','HEAD'),tracking=git('rev-parse','origin/int_main'),dirtyCount=len(git('status','--porcelain').splitlines()),executorPid=process.pid,jobs=len(state['jobs']),active=active,environments={k:state['environments'][k].get('releaseTag') for k in ('test','prod')})
(Path(__file__).parent/'local-baseline.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
