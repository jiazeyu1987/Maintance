"""Explicit actions bound to the sealed candidate and actual current receipts."""
import hashlib
import json
from pathlib import Path
import psutil
import sys
from datetime import datetime,timezone
from urllib.request import Request,build_opener,ProxyHandler

root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
base=root/'private/final-test-prod-20261208'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
state=read_state(root/'state/state.sqlite3')
pin=json.loads((task/'package-pin.json').read_text('utf-8'));tag=pin['releaseTag']
mode=sys.argv[1]
actions={'test-preflight':'check-prerequisites','publish-test':'publish-test','mark-tested':'mark-tested',
         'prod-preflight':'check-prerequisites','promote':'promote-prod','accept':'accept-prod'}
action=actions[mode];env='prod' if mode in ('prod-preflight','promote','accept') else 'test'
out=base/'prod/events-attempt' if env=='prod' else base
request_id='final-1208-'+tag+'-'+mode+('-events' if env=='prod' else '')
existing=[j for j in state['jobs'] if j.get('requestId')==request_id]
if existing:
    assert len(existing)==1 and existing[0]['action']==action
    print(json.dumps({k:existing[0].get(k) for k in ('id','status','action','releaseTag')}));raise SystemExit(0)
installation=json.loads((task.parent/'operational-events/registration-installation-result.json').read_text('utf-8'))
assert installation['status']=='installed'
assert psutil.Process(installation['newPid']).create_time()==installation['newCreated']
assert not any(j['status'] in ('running','queued') or j['status']=='interrupted' and not j.get('resolution') for j in state['jobs'])
package=next(p for p in state['packages'] if p['releaseTag']==tag)
for key in ('gitCommit','packageSha256','manifestSha256'):assert package[key]==pin[key]
assert hashlib.sha256((root/'state/packages'/tag/'manifest.json').read_bytes()).hexdigest()==pin['manifestSha256']
def succeeded(name,folder=out):
    receipt=json.loads((folder/(name+'-submission.json')).read_text('utf-8'))
    job=next(j for j in state['jobs'] if j['id']==receipt['id'])
    assert job['releaseTag']==tag and job['status']=='succeeded'
    return job
def reviewed(folder,environment):
    review=json.loads((folder/(environment+'-page-review.json')).read_text('utf-8'))
    assert review['releaseTag']==tag and review['packageSha256']==pin['packageSha256']
    assert review['status'] in ('PASS','PASS_WITH_OBSERVATIONS') and not review['blockers']
def test_passed():
    result=json.loads((base/'test-final-runtime-verification.json').read_text('utf-8'))
    assert result['status']=='PASS' and result['releaseTag']==tag and result['gitCommit']==pin['gitCommit']
    contract=json.loads((base/'database-contract-summary.json').read_text('utf-8'))
    assert contract['status']=='PASS' and contract['packageSha256']==pin['packageSha256']
    reviewed(base,'test')
if mode in ('test-preflight','publish-test'):assert package['stage']=='built'
if mode=='mark-tested':
    assert package['stage'] in ('test-deployed','tested');succeeded('publish-test');test_passed()
if mode in ('prod-preflight','promote'):
    assert package['stage']=='tested';test_passed();succeeded('mark-tested',base)
if mode in ('publish-test','promote'):
    succeeded('test-preflight' if env=='test' else 'prod-preflight')
    assert not any(j.get('releaseTag')==tag and j['action']==action for j in state['jobs'])
    drain=json.loads((out/('drain-'+env+'-history.private.jsonl')).read_text('utf-8').splitlines()[-1])
    assert drain['environment']==env and drain['fired']==drain['transactions']==drain['enabled']=='0' and not drain['runs'].strip()
    assert 0<=(datetime.now(timezone.utc)-datetime.fromisoformat(drain['observedAt'])).total_seconds()<120
if mode in ('publish-test','promote','accept'):
    scheduler=json.loads((out/('scheduler-'+env+'-audit-20261208.private.json')).read_text('utf-8'))
    assert scheduler['releaseTag']==tag and scheduler['environment']==env and not scheduler.get('intent') and not scheduler['restored']
    assert set(scheduler['changed'])=={j['id'] for j in scheduler['originalJobs'] if j['status']==1}
payload=dict(applicationId='intruoyi',releaseTag=tag,requestId=request_id)
if mode.endswith('preflight'):payload['operation']='publish-test' if env=='test' else 'promote-prod'
if mode=='accept':
    assert package['stage']=='prod-deployed'
    assert succeeded('promote')['technicalVerification']['status']=='passed'
    reviewed(out,'prod')
    payload['note']='Authorized same-package promotion; actual current nine-page readonly acceptance, version and changelog verified. All observations individually reviewed. Technical verification passed; open production. Full business write workflows are outside this smoke scope.'
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
with (out/(mode+'-intent.json')).open('x',encoding='utf-8') as stream:json.dump(payload,stream)
request=Request('http://127.0.0.1:'+str(config['port'])+'/actions/'+action,data=json.dumps(payload).encode(),
                headers={'Content-Type':'application/json','X-Release-Key':config['bridgeKey'],'X-Release-Actor':'codex-final-1208'})
with build_opener(ProxyHandler({})).open(request,timeout=60) as response:value=json.load(response)
(out/(mode+'-submission.json')).write_text(json.dumps(value),encoding='utf-8')
print(json.dumps({k:value.get(k) for k in ('id','status','action','releaseTag')}))
