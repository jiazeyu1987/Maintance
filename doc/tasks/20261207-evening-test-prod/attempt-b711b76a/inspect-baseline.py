"""Read-only current executor and authorized test/prod baseline."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import psutil

task=Path(__file__).resolve().parent
root=Path('C:/SpugHandoff/release');private=root/'private/validated-test-prod-20261207'
sys.path[:0]=[str(root/'source'),str(root/'source/ops/spug/release-center')]
from state_store import read_state
from intruoyi_runtime import Runtime
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
state=read_state(root/'state/state.sqlite3')
active=[dict(id=j['id'],status=j['status'],action=j['action']) for j in state['jobs']
        if j['status'] in ('running','queued') or (j['status']=='interrupted' and not j.get('resolution'))]
assert not active, 'Active or unresolved interrupted task'
process=psutil.Process(66224);assert process.create_time()==1796635286.079358
assert Path(process.cwd())==root/'source/ops/spug/release-center'
runtime=Runtime(config)

def observe(env):
    observation=runtime.observe(env)
    (private/(env+'-baseline.private.json')).write_text(json.dumps(observation),encoding='utf-8')
    registered=state['environments'][env]
    assert observation['releaseTag']==registered['releaseTag'], env+' version drift'
    assert observation['backendHealth']['status']=='UP' and observation['frontendHttpStatus']==200
    assert not observation['maintenance'] and not observation.get('runtimeOpeningPending')
    assert not observation.get('backupSourceBindingPending')
    return dict(environment=env,releaseTag=observation['releaseTag'],backendHealth='UP',frontendHttpStatus=200,
                maintenance=False,schemaSha256=observation['schemaSha256'],fingerprint=observation['fingerprint'],
                ledgerRecords=len(observation['ledgerRecords']))

with ThreadPoolExecutor(max_workers=2) as pool:
    targets=list(pool.map(observe,['test','prod']))
result=dict(status='PASS',executorPid=process.pid,jobs=len(state['jobs']),activeJobs=active,targets=targets)
(task/'baseline.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
