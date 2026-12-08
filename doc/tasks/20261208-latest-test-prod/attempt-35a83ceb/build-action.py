"""Idempotent explicit build admission with current v2 state inspection."""
import json
from pathlib import Path
import psutil
import sys
from types import SimpleNamespace
from urllib.request import Request,build_opener,ProxyHandler

task=Path(__file__).resolve().parent;root=Path('C:/SpugHandoff/release')
private=root/'private/final-test-prod-20261208'
sys.path[:0]=[str(root/'mt-repaired-1208'),str(root/'mt-repaired-1208/ops/spug/release-center')]
from state_store import read_state
from intruoyi_build import check_local_space
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
state=read_state(root/'state/state.sqlite3')
commit=json.loads((task/'candidate-pin.json').read_text('utf-8'))['commit']
mode=sys.argv[1];assert mode in ('preflight','build')
attempt=sys.argv[2] if len(sys.argv)>2 else ''
assert not attempt or attempt.replace('-','').isalnum()
suffix=('-'+attempt) if attempt else ''
request_id='final-1208-'+commit[:12]+'-'+mode+suffix
existing=[j for j in state['jobs'] if j.get('requestId')==request_id]
if existing:
    assert len(existing)==1
    print(json.dumps({k:existing[0].get(k) for k in ('id','status','action','releaseTag','currentStep')}))
    raise SystemExit(0)
assert not any(j['status'] in ('running','queued') or (j['status']=='interrupted' and not j.get('resolution')) for j in state['jobs'])
assert psutil.Process(66224).create_time()==1796635286.079358
assert json.loads((task/'preflight-result.json').read_text('utf-8'))['status']=='PASS'
if mode=='build':
    if attempt:
        original=next(j for j in state['jobs'] if j['requestId']=='final-1208-'+commit[:12]+'-build')
        assert original['id']=='JOB-10fcab93ee' and original['status']=='failed' and not original.get('releaseTag')
        assert original['currentStep']=='capture-saved-gxp-mode' and not original.get('effectsStarted')
        recovery=json.loads((task/'gxp-login-recheck.json').read_text('utf-8'))
        assert recovery['status']=='passed' and recovery['binding']['gitCommit']==commit
        if attempt=='menu-rechecked':
            previous=next(j for j in state['jobs'] if j['id']=='JOB-d1f61d882d')
            assert previous['status']=='failed' and previous['currentStep']=='migration-policy-and-history'
            assert previous['releaseTag']=='2026-12-08-19-16-10' and not previous.get('effectsStarted') and not previous.get('sealedPackage')
            assert not any(p['releaseTag']==previous['releaseTag'] for p in state['packages'])
            gate=json.loads((task/'menu-gate-diagnostic.json').read_text('utf-8'))
            assert gate['status']=='PASS' and gate['exitCode']==0 and gate['timeoutSeconds']==120
    for name in ('backend','frontend'):
        report=json.loads((task/(name+'-result.json')).read_text('utf-8'))
        assert report['status']=='PASS' and report['commit']==commit
    reviewed=json.loads((task/'build-scope-preflight.json').read_text('utf-8'))
    assert reviewed['status']=='PASS' and reviewed['commit']==commit and reviewed['scope']==['test','prod']
    assert any(j['id']==reviewed['originalJob'] and j['status'] in ('failed','succeeded') for j in state['jobs'])
storage=check_local_space(SimpleNamespace(c=config,root=root/'state'))
action='check-prerequisites' if mode=='preflight' else 'build-release'
payload=dict(applicationId='intruoyi',commit=commit,requestId=request_id)
if mode=='preflight':payload['operation']='build-release'
with (private/('build-'+mode+suffix+'-intent.json')).open('x',encoding='utf-8') as stream:
    json.dump(dict(payload=payload,storage=storage),stream)
request=Request('http://127.0.0.1:'+str(config['port'])+'/actions/'+action,
                data=json.dumps(payload).encode(),headers={'Content-Type':'application/json',
                'X-Release-Key':config['bridgeKey'],'X-Release-Actor':'codex-latest-1208'})
with build_opener(ProxyHandler({})).open(request,timeout=60) as response:
    value=json.load(response)
(private/('build-'+mode+suffix+'-submission.json')).write_text(json.dumps(value),encoding='utf-8')
print(json.dumps({k:value.get(k) for k in ('id','status','action','releaseTag')}))
