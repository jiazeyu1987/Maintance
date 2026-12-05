import json, sqlite3, psutil
from pathlib import Path
from urllib.request import Request, urlopen

root = Path('C:/SpugHandoff/release')
out = root/'private/refresh-test-prod-20261204/repaired-7e48ceecbf0a'
tag = '2026-12-04-22-47-37'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro', uri=True) as db:
    jobs = [json.loads(r[0]) for r in db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j")]
original = next(j for j in jobs if j['id']=='JOB-e11e0b02dc')
assert original['status']=='failed' and original['currentStep']=='publish-original-package-to-nas'
assert original['releaseTag']==tag and not original.get('effectsStarted') and not original.get('resolution')
assert original['buildWorktreeCleanup']['ownershipVerified'] is True
assert not Path(original['buildWorktree']).exists()
assert not psutil.pid_exists(69728) and not psutil.pid_exists(2684)
assert not any(j['status']=='running' for j in jobs)
assert psutil.Process(68024).create_time()==1796215283.485823
payload = dict(applicationId='intruoyi', releaseTag=tag, jobId=original['id'], decision='retry',
    requestId='test-refresh-7e48ceecbf0a-resume-sealed-20261204',
    note='Continue authorized test release from unchanged sealed package. Original Git cleanup exceeded 180 seconds; orphan child 69728 has exited, checkout physically removed and unregistered. Preserve timeout record; verify original archive and prior ownership proof, complete cleanup and NAS registration without compilation or deployment.')
with (out/'resume-sealed-intent.json').open('x', encoding='utf-8') as f:
    json.dump(payload, f, indent=2)
config=json.loads((root/'executor.private.json').read_text(encoding='utf-8'))
request=Request('http://127.0.0.1:'+str(config['port'])+'/actions/resolve-task',data=json.dumps(payload).encode(),
    headers={'Content-Type':'application/json','X-Release-Key':config['bridgeKey'],'X-Release-Actor':'codex-test-refresh-7e48ceecbf0a'})
with urlopen(request,timeout=60) as response:
    value=json.load(response)
(out/'resume-sealed-submission.json').write_text(json.dumps(value,indent=2),encoding='utf-8')
print(json.dumps({k:value.get(k) for k in ('id','action','status','releaseTag')}))
