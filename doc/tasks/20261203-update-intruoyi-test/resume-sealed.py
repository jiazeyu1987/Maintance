import json,sqlite3,sys
from pathlib import Path
from urllib.request import Request,urlopen
root=Path('C:/SpugHandoff/release')
out=root/'private/update-test-20261203'
binding=json.loads(Path(__file__).with_name('release-binding.json').read_text(encoding='utf-8'))
destination=out/'resume-sealed-submission.json'
assert not destination.exists(),'Original resume already submitted'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    rows=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.status') IN ('running','queued') OR json_extract(j.value,'$.id')=?",(binding['buildJobId'],))
    jobs=[json.loads(r[0]) for r in rows]
assert len(jobs)==1
j=jobs[0]
assert j['id']==binding['buildJobId'] and j['status']=='failed' and j.get('sealedPackage') and not j.get('resolution')
assert j['releaseTag']==binding['releaseTag'] and j['payload']['commit']==binding['commit'] and j['buildWorktreeCleanup']['ownershipVerified']
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from build_worktree_cleanup import _consumers
_consumers(Path(j['buildWorktree']).resolve())
c=json.loads((root/'executor.private.json').read_text(encoding='utf-8'))
payload=dict(applicationId='intruoyi',releaseTag=j['releaseTag'],jobId=j['id'],decision='retry',requestId='update-test-20261203-resume-sealed',note='Resume unchanged sealed original after owned cleanup exceeded 180 seconds; preserve original failure and verify original members. Complete cleanup and NAS only, no compilation or target deployment.')
with (out/'resume-sealed-intent.json').open('x',encoding='utf-8') as f:
    json.dump(payload,f,indent=2)
request=Request('http://127.0.0.1:'+str(c['port'])+'/actions/resolve-task',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Release-Key':c['bridgeKey'],'X-Release-Actor':'codex-update-test-20261203'})
with urlopen(request,timeout=60) as response:
    v=json.load(response)
destination.write_text(json.dumps(v,indent=2),encoding='utf-8')
print(json.dumps({k:v.get(k) for k in ('id','action','status','releaseTag')}))
