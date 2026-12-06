import json,sys,sqlite3,psutil
from pathlib import Path
from datetime import datetime,timezone
from urllib.request import Request,urlopen
root=Path('C:/SpugHandoff/release');base=root/'private/latest-7e8ece9d-20261206';out=base/'prod'
tag='2026-12-06-19-39-58';commit='7e8ece9dcf3fd00a200ac2cd49936a9efde3aee9';mode=sys.argv[1]
assert mode in ('preflight','promote','accept')
assert psutil.Process(68024).create_time()==1796215283.485823
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
 state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
jobs=state['jobs'];p=next(p for p in state['packages'] if p['releaseTag']==tag)
assert p['gitCommit']==commit and p['packageSha256']=='aaf122a80d92ce005e9b878737a76b19b08ed12f2070031f185aeca3bdfbfbc4'
assert not any(j['status'] in ('running','queued') or (j['status']=='interrupted' and not j.get('resolution')) for j in jobs)
test=json.loads((base/'test-retry1/test-final-runtime-verification.json').read_text('utf8'))
assert test['status']=='PASS' and test['releaseTag']==tag and test['gitCommit']==commit
contracts=json.loads((base/'test-retry1/database-contract-summary.json').read_text('utf8'))
assert contracts['status']=='PASS' and contracts['releaseTag']==tag and contracts['packageSha256']==p['packageSha256']
review=json.loads((base/'test-retry1/test-page-review.json').read_text('utf8'))
assert review['status'] in ('PASS','PASS_WITH_OBSERVATIONS') and review['releaseTag']==tag and not review['blockers']
payload=dict(applicationId='intruoyi',releaseTag=tag,requestId='refresh-2026-12-06-19-39-58-prod-'+mode)
action={'preflight':'check-prerequisites','promote':'promote-prod','accept':'accept-prod'}[mode]
if mode in ('preflight','promote'):assert p['stage']=='tested'
if mode=='preflight':payload['operation']='promote-prod'
if mode=='promote':
 pre=json.loads((out/'preflight-submission.json').read_text('utf8'))
 assert next(j for j in jobs if j['id']==pre['id'])['status']=='succeeded'
 assert not any(j['action']==action and j.get('releaseTag')==tag for j in jobs)
 d=json.loads((out/'drain-prod-history.private.jsonl').read_text('utf8').splitlines()[-1])
 assert d['environment']=='prod' and d['fired']==d['transactions']==d['enabled']=='0' and not d['runs'].strip()
 assert 0<=(datetime.now(timezone.utc)-datetime.fromisoformat(d['observedAt'])).total_seconds()<120
if mode in ('promote','accept'):
 receipt=json.loads((out/'scheduler-prod-audit-20261206.private.json').read_text('utf8'))
 assert receipt['releaseTag']==tag and receipt['environment']=='prod' and not receipt.get('intent') and not receipt['restored']
 assert set(receipt['changed'])=={j['id'] for j in receipt['originalJobs'] if j['status']==1}
if mode=='accept':
 deployment=json.loads((out/'promote-submission.json').read_text('utf8'))
 job=next(j for j in jobs if j['id']==deployment['id'])
 assert job['status']=='succeeded' and job['technicalVerification']['status']=='passed'
 ui=json.loads((out/'pages-prod-acceptance/menu-page.private.json').read_text('utf8'))
 assert ui['releaseTag']==tag and len(ui['checks'])==9 and all(x['status']=='PASS' for x in ui['checks'])
 review=json.loads((out/'prod-page-review.json').read_text('utf8'))
 assert review['status'] in ('PASS','PASS_WITH_OBSERVATIONS') and review['releaseTag']==tag and not review['blockers']
 payload['note']='Authorized current int_main same-package promotion. All nine required real readonly page checks passed through registered acceptance ingress; observations individually reviewed and retained. Technical verification passed. Open production; full business write flows are outside this acceptance scope.'
config=json.loads((root/'executor.private.json').read_text('utf8'))
with (out/(mode+'-intent.json')).open('x',encoding='utf8') as f:json.dump(payload,f)
request=Request('http://127.0.0.1:'+str(config['port'])+'/actions/'+action,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Release-Key':config['bridgeKey'],'X-Release-Actor':'codex-refresh-2026-12-06-19-39-58-prod'})
with urlopen(request,timeout=60) as response:value=json.load(response)
(out/(mode+'-submission.json')).write_text(json.dumps(value,indent=2),encoding='utf8')
print(json.dumps({k:value.get(k) for k in ('id','action','status','releaseTag')}))
