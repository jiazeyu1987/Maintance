"""Retire this task's duplicate upload after formal pre-effect reconciliation."""
import hashlib,json,sqlite3,subprocess,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent;out=root/'private/latest-7e8ece9d-20261206';tag='2026-12-06-19-39-58'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
j=next(x for x in state['jobs'] if x['id']=='JOB-fc02653259')
assert j['status']=='failed' and not j.get('effectsStarted') and j['resolution']['jobId']=='JOB-f38ff606cd' and j['resolution']['decision']=='abandon'
assert next(x for x in state['jobs'] if x['id']=='JOB-f38ff606cd')['status']=='succeeded'
assert not any(x['status'] in ('running','queued') for x in state['jobs'])
pkg=next(x for x in state['packages'] if x['releaseTag']==tag);assert pkg['stage']=='built'
local=Path(pkg['directory'])/'release.tar'
with local.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==pkg['packageSha256']
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));r.operation_context.binding=(j,lambda:None);p=r.profile('test');assert p['host']=='172.30.30.58'
code='base='+repr(p['stagingRoot'])+'\ncommon='+repr(p.get('operationLockRoot',p['stagingRoot']))+'\ntag='+repr(tag)+'\nexpected='+repr(pkg['packageSha256'])+'\n'+(root/'source/ops/spug/release-center/artifact_files.py').read_text('utf8')+'''
import fcntl,os
target=safe_file(Path(base),tag+'/release.tar');directory=target.parent
receipt=safe_file(Path(common),'.cleanup/latest-7e8ece9d-failed-upload.json')
assert not receipt.exists()
with safe_file(Path(common),'runtime-operation.lock').open('a') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert not any(x.name.startswith(('recovery','snapshot','resume','stage-verified')) for x in directory.iterdir())
 assert {x.name for x in directory.iterdir() if x.is_file()}=={'release.tar'}
 st=target.lstat();assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size==728770560 and sha(target)==expected
 before=shutil.disk_usage(directory).free
 result=dict(status='verified',path=str(target),originalJobId='JOB-fc02653259',resolutionJobId='JOB-f38ff606cd',sha256=expected,size=st.st_size,localOriginalRetained=True,freeBefore=before)
 with receipt.open('x',encoding='utf8') as f:json.dump(result,f)
 os.chmod(str(receipt),0o600)
 assert target.lstat().st_ino==st.st_ino
 target.unlink();assert not target.exists()
 result.update(status='PASS',freeAfter=shutil.disk_usage(directory).free,failedOperationReceiptsRetained=True)
 with receipt.open('w',encoding='utf8') as f:json.dump(result,f)
 print(json.dumps(result))
'''
with (out/'retire-owned-upload-intent.json').open('x',encoding='utf8') as f:json.dump(dict(jobId=j['id'],tag=tag,sha256=pkg['packageSha256']),f)
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=180)
(out/'retire-owned-upload-stderr.log').write_bytes(v.stderr);assert v.returncode==0,'Inspect receipt before retry'
d=json.loads(v.stdout);(task/'retired-owned-upload.json').write_text(json.dumps(d,indent=2),encoding='utf8');print(json.dumps(d))
