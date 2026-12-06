"""Close only the failed pre-effect attempt; preserve its failure and package."""
import json,sqlite3,psutil
from pathlib import Path
from urllib.request import Request,urlopen
root=Path('C:/SpugHandoff/release');out=root/'private/latest-7e8ece9d-20261206';tag='2026-12-06-19-39-58'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
 jobs=[json.loads(r[0]) for r in db.execute("SELECT value FROM release_state,json_each(payload,'$.jobs')")]
j=next(j for j in jobs if j['id']=='JOB-fc02653259')
assert j['status']=='failed' and j['releaseTag']==tag and j['currentStep']=='prepare-original-package'
assert not j.get('effectsStarted') and not j.get('remoteStatusRequired') and not j.get('resolution')
assert not any(o['action']=='deploy' for o in j.get('remoteOperations',[]))
assert not any(x['status'] in ('running','queued') for x in jobs)
audit=json.loads((out/'scheduler-test-audit-20261206.private.json').read_text('utf8'))
assert set(audit['changed'])==set(audit['restored']) and not audit.get('intent')
assert psutil.Process(68024).create_time()==1796215283.485823
payload=dict(applicationId='intruoyi',releaseTag=tag,jobId=j['id'],decision='abandon',requestId='latest-7e8ece9d-20261206-reconcile-space-failure',note='Preserve failed pre-effect test attempt: original archive uploaded, verify-stage failed storage budget before unpacking/import/deploy. Original test version remains healthy and all eight original schedulers restored. Close this attempt only after executor verifies original fingerprint; same immutable package remains intended for a later explicit retry after storage remediation. No deployment or acceptance success claimed.')
with (out/'reconcile-space-intent.json').open('x',encoding='utf8') as f:json.dump(payload,f,indent=2)
c=json.loads((root/'executor.private.json').read_text('utf8'))
q=Request('http://127.0.0.1:'+str(c['port'])+'/actions/resolve-task',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Release-Key':c['bridgeKey'],'X-Release-Actor':'codex-latest-7e8ece9d'})
with urlopen(q,timeout=60) as r:v=json.load(r)
(out/'reconcile-space-submission.json').write_text(json.dumps(v,indent=2),encoding='utf8')
print(json.dumps({k:v.get(k) for k in ('id','action','status','releaseTag')}))
