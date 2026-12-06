"""Read-only exact duplicate-archive plan; requires separate user approval to apply."""
import json,sys,sqlite3,hashlib,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent;out=root/'private/latest-7e8ece9d-20261206'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
from post_release_cleanup import protected_tags
tag='2026-12-04-22-47-37'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
assert tag not in protected_tags(state)
p=next(p for p in state['packages'] if p['releaseTag']==tag);assert p['stage']=='built'
folder=Path(p['directory']);m=json.loads((folder/'manifest.json').read_text('utf8'))
assert hashlib.sha256((folder/'manifest.json').read_bytes()).hexdigest()==p['manifestSha256']
expected={'release.tar':p['packageSha256'],'images.tar':next(f['sha256'] for f in m['files'] if f['name']=='images.tar')}
for name,digest in expected.items():
 with (folder/name).open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==digest
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));profile=r.profile('test');assert profile['host']=='172.30.30.58'
code='root='+repr(profile['stagingRoot'])+'\ntag='+repr(tag)+'\nexpected='+repr(expected)+'''
import json,os,hashlib,stat
from pathlib import Path
d=Path(root)/tag
assert d.resolve()==d and not d.is_symlink()
assert not any(f.name.startswith(('recovery','snapshot','resume')) for f in d.iterdir())
files=[]
for name,wanted in expected.items():
 p=d/name;s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_dev==d.stat().st_dev
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 assert h.hexdigest()==wanted
 files.append(dict(path=str(p),size=s.st_size,sha256=wanted,inode=s.st_ino,device=s.st_dev))
print(json.dumps(files))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+profile['host'],profile['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=180);assert v.returncode==0,'Duplicate-archive proof failed'
files=json.loads(v.stdout)
result=dict(status='READY_FOR_USER_APPROVAL',host=profile['host'],releaseTag=tag,files=files,totalBytes=sum(f['size'] for f in files),localOriginalDirectory=str(folder),localOriginalHashesVerified=True,protected=False,scope='Only two duplicate historical transport archives; preserve manifest, SQL, all recovery data, running containers/images, other releases and NAS. No removal performed.')
(task/'space-cleanup-plan.json').write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps(result))
