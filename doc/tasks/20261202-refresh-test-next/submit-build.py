"""Submit exactly one build for the independently checked committed candidate."""
import json, sqlite3, subprocess, sys
from pathlib import Path
from urllib.request import Request, urlopen
root=Path('C:/SpugHandoff/release')
worktree=root/'refresh-test-20261202'
report=json.loads(Path(__file__).with_name('candidate-preflight.json').read_text(encoding='utf-8'))
commit=sys.argv[1]
attempt=int(sys.argv[2]) if len(sys.argv)>2 else 1
assert attempt in (1,2)
assert report['commit']==commit and not report['errors']
target=json.loads(Path(__file__).with_name('test-target-preflight.json').read_text(encoding='utf-8'))
assert target['commit']==commit and target['environment']=='test'
assert all(value.strip()=='TARGET_PREFLIGHT_PASS:'+mid for mid,value in target['results'].items())
assert subprocess.check_output(['git','-C',str(worktree),'rev-parse','HEAD']).decode().strip()==commit
assert not subprocess.check_output(['git','-C',str(worktree),'status','--porcelain']).strip()
request_id='refresh-test-20261202-build-'+commit[:12]
if attempt==2:
    request_id+='-retry2'
    proof=json.loads((root/'private/refresh-test-20261202/docker-probe-recheck.json').read_text(encoding='utf-8'))
    assert proof['status']=='PASS' and proof['returncode']==0 and not proof['errors']
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    if attempt==2:
        original=json.loads(db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')='JOB-e942328408'").fetchone()[0])
        assert original['status']=='failed' and original['currentStep']=='build-complete-images'
        assert original['payload']['commit']==commit
    jobs=[json.loads(row[0]) for row in db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.status') IN ('running','queued') OR json_extract(j.value,'$.requestId')=?",(request_id,))]
assert not jobs,'Existing active or same-request job: inspect original instead of resubmitting'
config=json.loads((root/'executor.private.json').read_text(encoding='utf-8'))
assert subprocess.check_output(['git','-C',config['repo'],'rev-parse','int_main']).decode().strip()==commit
payload=dict(applicationId='intruoyi',commit=commit,requestId=request_id)
req=Request('http://127.0.0.1:'+str(config['port'])+'/actions/build-release',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Release-Key':config['bridgeKey'],'X-Release-Actor':'codex-refresh-test-20261202'})
with urlopen(req,timeout=60) as response:
    value=json.load(response)
out=root/'private/refresh-test-20261202'
out.mkdir(exist_ok=True)
destination=out/('build-submission.json' if attempt==1 else 'build-submission-2.json')
assert not destination.exists(),'Submission receipt already exists'
destination.write_text(json.dumps(value,indent=2),encoding='utf-8')
print(json.dumps({k:value.get(k) for k in ('id','action','status','releaseTag')}))
