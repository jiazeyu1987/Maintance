import json,sqlite3,sys,psutil
from pathlib import Path
from urllib.request import Request,urlopen
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-20261202'
destination=out/'resume-sealed-submission.json'
assert not destination.exists(),'Original resume already submitted'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    rows=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.status') IN ('running','queued') OR json_extract(j.value,'$.id')='JOB-0737a74061'")
    jobs=[json.loads(r[0]) for r in rows]
assert len(jobs)==1
j=jobs[0];assert j['id']=='JOB-0737a74061' and j['status']=='failed' and j.get('sealedPackage') and not j.get('resolution')
assert j['releaseTag']=='2026-12-02-22-39-51' and j['buildWorktreeCleanup']['ownershipVerified']
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from build_worktree_cleanup import _consumers
_consumers(Path(j['buildWorktree']).resolve())
c=json.loads((root/'executor.private.json').read_text(encoding='utf-8'))
payload=dict(applicationId='intruoyi',releaseTag=j['releaseTag'],jobId=j['id'],decision='retry',requestId='refresh-test-223951-resume-sealed',note='Resume unchanged sealed original after verified owned worktree removal exceeded 180 seconds; preserve failure, verify every original member, finish cleanup and NAS only. No rebuild or target deployment.')
request=Request('http://127.0.0.1:'+str(c['port'])+'/actions/resolve-task',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Release-Key':c['bridgeKey'],'X-Release-Actor':'codex-refresh-test-20261202'})
with urlopen(request,timeout=60) as response:v=json.load(response)
destination.write_text(json.dumps(v,indent=2),encoding='utf-8')
print(json.dumps({k:v.get(k) for k in ('id','action','status','releaseTag')}))
