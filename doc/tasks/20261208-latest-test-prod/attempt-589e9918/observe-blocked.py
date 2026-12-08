"""Read-only confirmation of candidate failure and untouched runtime."""
import datetime
import json
from pathlib import Path
import sys
from concurrent.futures import ThreadPoolExecutor
root = Path('C:/SpugHandoff/release')
task = Path(__file__).resolve().parent
sys.path[:0] = [str(root/'source'), str(root/'source/ops/spug/release-center')]
from state_store import read_state
from intruoyi_runtime import Runtime
config = json.loads((root/'executor.private.json').read_text(encoding='utf-8-sig'))
state = read_state(Path(config['stateDir'])/'state.sqlite3')
active = [{k:j.get(k) for k in ('id','action','status','releaseTag','currentStep')}
          for j in state['jobs'] if j['status'] in ('running','queued') or
          (j['status']=='interrupted' and not j.get('resolution'))]
assert not active, 'Unexpected active job; do not race the running operation'
runtime = Runtime(config)
def observe(env):
    value = runtime.observe(env)
    return dict(environment=env, releaseTag=value['releaseTag'], backendHealth=value['backendHealth']['status'],
                frontendHttpStatus=value['frontendHttpStatus'], maintenance=value['maintenance'],
                runtimeOpeningPending=bool(value.get('runtimeOpeningPending')),
                backupSourceBindingPending=bool(value.get('backupSourceBindingPending')))
with ThreadPoolExecutor(max_workers=2) as pool:
    targets = list(pool.map(observe, ['test','prod']))
result = dict(observedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), activeJobs=active,
              ownedJobs=[{k:j.get(k) for k in ('id','action','status','releaseTag','currentStep')}
                         for j in state['jobs'] if str(j.get('requestId','')).startswith('repaired-1208-')],
              targets=targets)
(task/'blocked-runtime-observation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
