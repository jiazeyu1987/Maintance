"""Create fresh per-release helpers only after the bound build succeeds."""
import json,sqlite3,subprocess,hashlib
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).parent
old=root/'private/refresh-test-prod-20261204/repaired-7e48ceecbf0a'
out=root/'private/refresh-test-prod-20261204/final-d7a029af8'
commit='d7a029af8f0f920c486e783ae964cbdc31a736d5'
submission=json.loads((out/'build-submission.json').read_text('utf8'))
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
 job=json.loads(db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(submission['id'],)).fetchone()[0])
if job['status']!='succeeded':
 recovery_submission=json.loads((out/'resume-sealed-submission.json').read_text('utf8'))
 with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
  recovery=json.loads(db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(recovery_submission['id'],)).fetchone()[0])
 assert recovery['status']=='succeeded' and recovery['originalBuildJobId']==job['id']
 assert recovery['releaseTag']==job['releaseTag'] and job['resolution']['jobId']==recovery['id']
 assert job['buildWorktreeCleanup']['status']=='passed'
 assert recovery['result']['packageSha256']==job['sealedPackage']['packageSha256']
tag=job['releaseTag'];manifest=json.loads((root/'state/packages'/tag/'manifest.json').read_text('utf8'))
assert manifest['gitCommit']==commit and manifest['releaseTag']==tag
pins=[]
for name in ('test-actions.py','scheduler-control.cjs','drain-poll.py','final-runtime.py','pages-test/menu-page-check.cjs'):
 text=(old/name).read_text('utf8').replace('repaired-7e48ceecbf0a','final-d7a029af8').replace('2026-12-04-22-47-37',tag).replace('7e48ceecbf0aa7b1c13f3e30b9250dea607a10f8',commit).replace('test-refresh-7e48ceecbf0a','test-refresh-d7a029af8')
 dest=out/name;dest.parent.mkdir(exist_ok=True)
 with dest.open('x',encoding='utf8') as f:f.write(text)
 if dest.suffix=='.py':compile(text,str(dest),'exec')
 else:subprocess.run(['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(dest)],check=True)
 pins.append({'path':str(dest),'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()})
audit=(task.parent/'repaired-7e48ceecbf0a/audit-package.py').read_text('utf8').replace('mt-refresh-1204','mt-refresh-1205').replace('2026-12-04-22-47-37',tag).replace('7e48ceecbf0aa7b1c13f3e30b9250dea607a10f8',commit)
with (task/'audit-package.py').open('x',encoding='utf8') as f:f.write(audit)
(task/'helper-pins.json').write_text(json.dumps({'releaseTag':tag,'commit':commit,'files':pins},indent=2),encoding='utf8')
print(json.dumps({'releaseTag':tag,'commit':commit,'prepared':len(pins)}))
