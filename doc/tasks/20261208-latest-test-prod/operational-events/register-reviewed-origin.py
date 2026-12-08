"""Adopt the explicitly reviewed production origin through the official action."""
import json,sys
from pathlib import Path
from urllib.request import Request,build_opener,ProxyHandler
import psutil
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
from intruoyi_runtime import Runtime
from registered_operational_events import digest,require_release_window
installed=json.loads((task/'registration-installation-result.json').read_text('utf-8'))
assert installed['status']=='installed' and installed['historyPreserved']
assert psutil.Process(installed['newPid']).create_time()==installed['newCreated']
c=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
out=root/'private/final-test-prod-20261208/prod/events-attempt'
request_id='final-1208-prod-register-approved-event-reconciled'
state=read_state(root/'state/state.sqlite3')
existing=[j for j in state['jobs'] if j.get('requestId')==request_id]
assert not existing,'Existing submission requires inspection'
assert not any(j['status'] in ('running','queued') for j in state['jobs'])
observed=Runtime(c).observe('prod')
live=json.loads((task/'live-readonly-install-result.json').read_text('utf-8'))
proof=observed['operationalEventProof']
assert observed['releaseTag']=='2026-12-07-22-02-52' and observed['backendHealth']['status']=='UP' and observed['frontendHttpStatus']==200
assert not observed['maintenance'] and observed['readOnly']==dict(read_only=False,super_read_only=False)
assert proof['fullSchemaSha256']==live['fullSchemaSha256'] and proof['applicationSchemaSha256']==live['applicationSchemaSha256']
assert proof['contractSha256']==live['contractSha256']==installed['contractSha256']
require_release_window(proof,max(3600,c.get('operationTimeout',3600))+600)
(out/'reviewed-origin.private.json').write_text(json.dumps(observed),encoding='utf-8')
payload=dict(applicationId='intruoyi',target='prod',requestId=request_id,
    note='User confirmed DCC timezone and ERP Dec9 05:00 plan; preserve exact existing event. Complete schema/runtime review and committed contract tests recorded in 20261208-latest-test-prod/operational-events. Original failed preflight retained.')
with (out/'registration-reconciled-intent.json').open('x',encoding='utf-8') as stream:json.dump(payload,stream)
with (task/'execution-log.md').open('a',encoding='utf-8') as stream:stream.write('\nGREEN: experience-preflight -> PASS; installed identity/state preserved, fresh real production origin matches reviewed complete schema and exact approved event, original services healthy, approved window valid; registering only production through official action.\n')
request=Request('http://127.0.0.1:'+str(c['port'])+'/actions/register-targets',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Release-Key':c['bridgeKey'],'X-Release-Actor':'codex-final-1208'})
with build_opener(ProxyHandler({})).open(request,timeout=60) as response:value=json.load(response)
(out/'registration-submission.json').write_text(json.dumps(value),encoding='utf-8')
print(json.dumps({k:value.get(k) for k in ('id','status','action')}))
