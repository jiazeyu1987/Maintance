"""Submit once, only after the committed candidate and real target checks pass."""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.request import Request, urlopen
import psutil

root=Path('C:/SpugHandoff/release')
task=Path(__file__).parent
out=root/'private/refresh-test-prod-20261204/latest-20fa2d04b'
worktree=root/'app-refresh-1205'
config=json.loads((root/'executor.private.json').read_text(encoding='utf-8'))
report=json.loads((task/'candidate-preflight.json').read_text(encoding='utf-8'))
target=json.loads((task/'test-target-preflight.json').read_text(encoding='utf-8'))
commit=report['commit']
frontend=json.loads((out/'isolated-frontend-lf.json').read_text(encoding='utf-8'))
assert frontend['commit']==commit and frontend['exitCode']==0
assert '# fail 0' in frontend['summary'] and '# skipped 0' in frontend['summary']
assert (task/'mysql-migration-pass.json').exists(), 'Require isolated migration receipt'
backend=json.loads((out/'backend-tests.json').read_text(encoding='utf8'))
assert backend['commit']==commit and backend['exitCode']==0 and len(backend['tests'])==7
assert all(t['tests']>0 and t['failures']==t['errors']==t['skipped']==0 for t in backend['tests'])
assert report['status']=='PASS' and not report['errors']
assert target['commit']==commit and target['environment']=='test'
assert all(value.strip()=='TARGET_PREFLIGHT_PASS:'+mid for mid,value in target['results'].items())
assert subprocess.check_output(['git','-C',str(worktree),'rev-parse','HEAD']).decode().strip()==commit
assert not subprocess.check_output(['git','-C',str(worktree),'status','--porcelain']).strip()
assert subprocess.check_output(['git','-C',config['repo'],'rev-parse','int_main']).decode().strip()==commit
request_id='refresh-test-prod-20261204-build-'+commit[:12]
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    rows=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.status') IN ('running','queued') OR json_extract(j.value,'$.requestId')=?",(request_id,))
    jobs=[json.loads(row[0]) for row in rows]
assert not jobs,'Active or original request exists; inspect it instead of resubmitting'
executor=psutil.Process(68024)
assert executor.create_time()==1796215283.485823 and any(a.endswith('intruoyi_executor.py') for a in executor.cmdline())
sys.path[:0]=[str(root/'mt-refresh-1205'),str(root/'mt-refresh-1205/ops/spug/release-center')]
from intruoyi_build import check_local_space
storage=check_local_space(SimpleNamespace(c=config,root=root/'state'))
images={role:subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',name],timeout=30).decode().strip() for role,name in config['localRuntimeImages'].items() if role in ('backend','frontend')}
assert set(images)=={'backend','frontend'} and all(v.startswith('sha256:') for v in images.values())
intent=dict(requestId=request_id,commit=commit,storage=storage,baseImages=images)
with (out/'build-intent.json').open('x',encoding='utf-8') as f:
    json.dump(intent,f,indent=2)
payload=dict(applicationId='intruoyi',commit=commit,requestId=request_id)
request=Request('http://127.0.0.1:'+str(config['port'])+'/actions/build-release',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Release-Key':config['bridgeKey'],'X-Release-Actor':'codex-refresh-test-prod-20261204'})
with urlopen(request,timeout=60) as response:
    result=json.load(response)
(out/'build-submission.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps({k:result.get(k) for k in ('id','action','status','releaseTag')}))
