"""Apply the user's exact two-file approval with retained originals and shared lock."""
import hashlib,json,sqlite3,subprocess,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent;out=root/'private/latest-7e8ece9d-20261206'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
from post_release_cleanup import protected_tags
plan=json.loads((task/'space-cleanup-plan.json').read_text('utf8'));tag=plan['releaseTag']
assert tag=='2026-12-04-22-47-37' and plan['host']=='172.30.30.58'
assert {Path(x['path']).name for x in plan['files']}=={'release.tar','images.tar'} and len(plan['files'])==2
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
assert tag not in protected_tags(state) and not any(j['status'] in ('running','queued') for j in state['jobs'])
for item in plan['files']:
 with (Path(plan['localOriginalDirectory'])/Path(item['path']).name).open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==item['sha256']
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));p=r.profile('test');assert p['host']==plan['host']
o=r.observe('test');assert o['releaseTag']=='2026-12-06-02-11-47' and o['backendHealth']['status']=='UP' and o['frontendHttpStatus']==200 and not o['maintenance']
code='plan='+repr(plan)+'\ncommon='+repr(p.get('operationLockRoot',p['stagingRoot']))+'\n'+(root/'source/ops/spug/release-center/artifact_files.py').read_text('utf8')+'''
import fcntl,os
from datetime import datetime,timezone
base=Path(common);target=base/plan['releaseTag']
assert target.resolve()==target and target.parent==base
paths=[safe_file(base,plan['releaseTag']+'/'+Path(x['path']).name) for x in plan['files']]
assert [str(p) for p in paths]==[x['path'] for x in plan['files']]
receipt=safe_file(base,'.cleanup/latest-7e8ece9d-approved-space.json')
assert receipt.parent.is_dir() and not receipt.exists()
with safe_file(base,'runtime-operation.lock').open('a') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert not any(f.name.startswith(('recovery','snapshot','resume')) for f in target.iterdir())
 ids=subprocess.check_output(['docker','ps','-aq']).decode().split()
 containers=json.loads(subprocess.check_output(['docker','inspect']+ids)) if ids else []
 for c in containers:
  for m in c.get('Mounts',[]):
   source=m.get('Source','').rstrip('/')
   assert not any(source and (str(x)==source or str(x).startswith(source+'/')) for x in paths),'Archive has container mount reference'
 before={f.name:(f.stat().st_size,f.stat().st_ino) for f in target.iterdir() if f not in paths}
 for path,item in zip(paths,plan['files']):
  st=path.lstat();assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size==item['size'] and st.st_ino==item['inode'] and st.st_dev==item['device']
  assert sha(path)==item['sha256']
 free=shutil.disk_usage(base).free
 result=dict(status='running',approval='User explicitly approved these two historical duplicate transport archives',files=plan['files'],deleted=[],freeBefore=free)
 with receipt.open('x',encoding='utf8') as f:json.dump(result,f)
 os.chmod(str(receipt),0o600)
 for path,item in zip(paths,plan['files']):
  st=path.lstat();assert st.st_ino==item['inode'] and st.st_dev==item['device'] and st.st_size==item['size']
  path.unlink();assert not path.exists();result['deleted'].append(str(path))
  with receipt.open('w',encoding='utf8') as f:json.dump(result,f)
 assert before=={f.name:(f.stat().st_size,f.stat().st_ino) for f in target.iterdir()}
 result.update(status='PASS',otherEntriesUnchanged=True,freeAfter=shutil.disk_usage(base).free,finishedAt=datetime.now(timezone.utc).isoformat())
 with receipt.open('w',encoding='utf8') as f:json.dump(result,f)
 print(json.dumps(result))
'''
with (out/'approved-space-cleanup-intent.json').open('x',encoding='utf8') as f:json.dump(plan,f)
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=240)
(out/'approved-space-cleanup-stderr.log').write_bytes(v.stderr)
assert v.returncode==0,'Cleanup interrupted: inspect exact remote receipt before any retry'
result=json.loads(v.stdout);assert result['status']=='PASS'
(task/'approved-space-cleanup-result.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(result))
