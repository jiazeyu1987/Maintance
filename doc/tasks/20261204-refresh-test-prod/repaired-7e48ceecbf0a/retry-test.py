import json,sys,sqlite3,psutil
from pathlib import Path
from datetime import datetime,timezone
from urllib.request import Request,urlopen
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-prod-20261204/repaired-7e48ceecbf0a'
tag='2026-12-04-22-47-37';mode=sys.argv[1]
assert mode in ('status','preflight','publish')
assert psutil.Process(68024).create_time()==1796215283.485823
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
 state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
jobs=state['jobs'];package=next(p for p in state['packages'] if p['releaseTag']==tag)
if mode=='status':
 print(json.dumps({'packageStage':package['stage'],'jobs':[{k:j.get(k) for k in ('id','action','status','currentStep','error','resolution')} for j in jobs if j.get('releaseTag')==tag]},ensure_ascii=False))
 sys.exit()
original=next(j for j in jobs if j['id']=='JOB-a511086a35')
closure=next(j for j in jobs if j['id']=='JOB-db68fb47a4')
assert original['status']=='failed' and original['resolution']['decision']=='abandon'
assert original['resolution']['jobId']==closure['id'] and closure['status']=='succeeded'
assert not any(j['status']=='running' or (j['status']=='interrupted' and not j.get('resolution')) for j in jobs)
assert package['stage']=='built' and package['gitCommit']=='7e48ceecbf0aa7b1c13f3e30b9250dea607a10f8'
assert package['packageSha256']=='d388a622ca9c9b9f83bebc691826714317e98459c12dd495969d9ca57e1133db'
payload=dict(applicationId='intruoyi',releaseTag=tag,requestId='refresh-224737-after-origin-restored-'+mode)
action='check-prerequisites' if mode=='preflight' else 'publish-test'
if mode=='preflight':payload['operation']='publish-test'
else:
 pre=json.loads((out/'retry-preflight-submission.json').read_text('utf8'))
 assert next(j for j in jobs if j['id']==pre['id'])['status']=='succeeded'
 assert not any(j['action']=='publish-test' and j.get('releaseTag')==tag and j['id']!=original['id'] for j in jobs)
 receipt=json.loads((out/'scheduler-test-audit-20261204.private.json').read_text('utf8'))
 assert receipt['releaseTag']==tag and receipt['environment']=='test'
 assert set(receipt['changed'])=={j['id'] for j in receipt['originalJobs'] if j['status']==1}
 assert not receipt.get('intent') and not receipt['restored']
 d=json.loads((out/'drain-test-history.private.jsonl').read_text('utf8').splitlines()[-1])
 assert d['environment']=='test' and d['fired']==d['transactions']==d['enabled']=='0' and not d['runs'].strip()
 assert 0<=(datetime.now(timezone.utc)-datetime.fromisoformat(d['observedAt'])).total_seconds()<120
config=json.loads((root/'executor.private.json').read_text('utf8'))
with (out/('retry-'+mode+'-intent.json')).open('x',encoding='utf8') as f:json.dump(payload,f)
request=Request('http://127.0.0.1:'+str(config['port'])+'/actions/'+action,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Release-Key':config['bridgeKey'],'X-Release-Actor':'codex-test-refresh-7e48ceecbf0a'})
with urlopen(request,timeout=60) as response:value=json.load(response)
(out/('retry-'+mode+'-submission.json')).write_text(json.dumps(value,indent=2),encoding='utf8')
print(json.dumps({k:value.get(k) for k in ('id','action','status','releaseTag')}))
