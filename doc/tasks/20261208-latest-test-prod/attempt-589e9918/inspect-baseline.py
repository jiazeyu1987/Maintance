"""Observe only the two authorized targets using the current installed runtime."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import psutil

task=Path(__file__).resolve().parent
root=Path('C:/SpugHandoff/release');private=root/'private/repaired-test-prod-20261208'
sys.path[:0]=[str(root/'source'),str(root/'source/ops/spug/release-center')]
from state_store import read_state
from intruoyi_runtime import Runtime
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
state=read_state(Path(config['stateDir'])/'state.sqlite3')
assert not any(j['status'] in ('running','queued') or (j['status']=='interrupted' and not j.get('resolution')) for j in state['jobs'])
pin=json.loads((task/'local-baseline.json').read_text('utf-8'))['executor']
process=psutil.Process(pin['pid']);assert process.create_time()==pin['createTime']
assert process.cwd()==pin['cwd']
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
result=dict(status='PASS',executorPid=process.pid,jobs=len(state['jobs']),targets=targets)
(task/'baseline.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
