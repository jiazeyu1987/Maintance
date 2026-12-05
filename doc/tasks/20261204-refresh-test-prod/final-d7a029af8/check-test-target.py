"""Execute only the fixed candidate's read-only test target admissions."""
import datetime
import hashlib
import json
import subprocess
import sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
worktree=root/'app-refresh-1205'
maintenance=root/'mt-refresh-1205'
src=maintenance/'ops/spug/release-center'
sys.path[:0]=[str(maintenance),str(src)]
from intruoyi_runtime import Runtime, ssh_source_bytes
from ops.release.release_target_preflight_contract import validate
report=json.loads(Path(__file__).with_name('candidate-preflight.json').read_text(encoding='utf-8'))
assert report['status']=='PASS' and not report['errors']
assert subprocess.check_output(['git','-C',str(worktree),'rev-parse','HEAD']).decode().strip()==report['commit']
assert not subprocess.check_output(['git','-C',str(worktree),'status','--porcelain']).strip()
queries={}
pins={}
for mid in report['targets']['test']['apply']:
    path=worktree/'IntRuoyiBackend/sql/mysql/target-preflight'/(mid+'.preflight.sql')
    if not path.exists():
        continue  # The formal planner already rejects absent required checks.
    validate(path,mid)
    queries[mid]=path.read_text(encoding='utf-8')
    pins[mid]=hashlib.sha256(path.read_bytes()).hexdigest()
r=Runtime(json.loads((root/'executor.private.json').read_text(encoding='utf-8')))
profile=r.profile('test')
assert profile['host']=='172.30.30.58'
module=(src/'intruoyi_remote.py').read_text(encoding='utf-8').split("if __name__ == '__main__':")[0]
code=module+'\np='+repr(profile)+'\nqueries='+repr(queries)+'\nprint(json.dumps({k:sql(p,q) for k,q in queries.items()},ensure_ascii=False))\n'
process=subprocess.run(['ssh',*r.ssh_options(),'root@'+profile['host'],profile['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=120)
assert process.returncode==0,'Test target preflight execution failed'
values=json.loads(process.stdout)
result=dict(environment='test',commit=report['commit'],observedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),sha256=pins,results=values)
Path(__file__).with_name('test-target-preflight.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
assert all(values[mid].strip()=='TARGET_PREFLIGHT_PASS:'+mid for mid in queries),'Test target checks failed'
print(json.dumps(dict(status='PASS',environment='test',commit=report['commit'],checks=list(queries))))
