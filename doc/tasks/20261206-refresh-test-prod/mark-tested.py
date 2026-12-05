import json,sqlite3,psutil
from pathlib import Path
from urllib.request import Request,urlopen
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-prod-20261206'
tag='2026-12-06-02-11-47';commit='1cb7cb3f1ced0ff3f57f33ba11bc4664633b19d2'
assert psutil.Process(68024).create_time()==1796215283.485823
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
jobs=state['jobs'];pkg=next(p for p in state['packages'] if p['releaseTag']==tag)
assert pkg['stage']=='test-deployed' and pkg['gitCommit']==commit
assert not any(j['status'] in ('running','queued') or j['status']=='interrupted' and not j.get('resolution') for j in jobs)
assert not any(j['action']=='mark-tested' and j.get('releaseTag')==tag for j in jobs)
runtime=json.loads((out/'test-final-runtime-verification.json').read_text('utf8'))
contracts=json.loads((out/'database-contract-summary.json').read_text('utf8'))
review=json.loads((out/'test-page-review.json').read_text('utf8'))
for proof in (runtime,contracts,review):
    assert proof['releaseTag']==tag and proof['packageSha256']==pkg['packageSha256']
assert runtime['status']==contracts['status']=='PASS'
assert review['status'] in ('PASS','PASS_WITH_OBSERVATIONS') and not review['blockers']
assert len(review['checks'])==9 and all(c['status']=='PASS' for c in review['checks'])
payload=dict(applicationId='intruoyi',releaseTag=tag,requestId='refresh-test-prod-20261206-mark-tested',note='Same sealed package passed test runtime identity, database contracts and nine required real readonly UI acceptance checks. Observations individually reviewed; full business write flows outside declared release acceptance scope.')
with (out/'mark-tested-intent.json').open('x',encoding='utf8') as f:json.dump(payload,f)
c=json.loads((root/'executor.private.json').read_text('utf8'))
req=Request('http://127.0.0.1:'+str(c['port'])+'/actions/mark-tested',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Release-Key':c['bridgeKey'],'X-Release-Actor':'codex-refresh-test-prod-20261206'})
with urlopen(req,timeout=60) as response:result=json.load(response)
(out/'mark-tested-submission.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps({k:result.get(k) for k in ('id','action','status','releaseTag')}))
