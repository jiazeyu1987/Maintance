import json
from pathlib import Path
import psutil
import sys
from urllib.request import Request,build_opener,ProxyHandler

root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
out=root/'private/latest-test-prod-20261207'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
state=read_state(root/'state/state.sqlite3')
request_id='latest-1207-build-cleanup-resume'
existing=[j for j in state['jobs'] if j.get('requestId')==request_id]
if existing:
    assert len(existing)==1
    print(json.dumps({k:existing[0].get(k) for k in ('id','status','action','releaseTag')}));raise SystemExit(0)
assert not any(j['status'] in ('running','queued') for j in state['jobs'])
original=next(j for j in state['jobs'] if j['id']=='JOB-1fde7ea1e2')
assert original['status']=='failed' and not original.get('resolution') and not original.get('effectsStarted')
assert original['error']=='Owned checkout deletion still running; retry observes the same operation'
operation=original['buildWorktreeCleanup']['removalOperation']
receipt=Path(operation['requestFile']).with_suffix('.result.json')
result=json.loads(receipt.read_text('utf-8'))
assert result['status']=='exited' and result['gitRemovalExitCode']==0
for key in ('token','repo','path','commit'):assert result[key]==operation[key]
assert not Path(operation['path']).exists()
assert psutil.Process(69876).create_time()==1796616290.325044
payload=dict(applicationId='intruoyi',jobId=original['id'],releaseTag=original['releaseTag'],decision='retry',
             note='Continue the original sealed package after the durable cleanup worker exited successfully. Preserve original failure and releaseTag; no rebuild, no second deletion, no target deployment.',requestId=request_id)
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
with (out/'build-resume-intent.json').open('x',encoding='utf-8') as stream:json.dump(payload,stream)
request=Request('http://127.0.0.1:'+str(config['port'])+'/actions/resolve-task',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Release-Key':config['bridgeKey'],'X-Release-Actor':'codex-latest-1207'})
with build_opener(ProxyHandler({})).open(request,timeout=60) as response:value=json.load(response)
(out/'build-resume-submission.json').write_text(json.dumps(value),encoding='utf-8')
print(json.dumps({k:value.get(k) for k in ('id','status','action','releaseTag')}))
