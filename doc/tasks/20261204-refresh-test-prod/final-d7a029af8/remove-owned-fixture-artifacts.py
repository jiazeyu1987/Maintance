import hashlib,json,stat,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release').resolve();task=Path(__file__).parent
proof=json.loads((task/'fixture-artifact-ownership.json').read_text('utf8'));assert proof['status']=='PASS'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from build_worktree_cleanup import _consumers
removed=[]
for record in proof['worktrees']:
 repo=Path(record['worktree']).resolve();assert repo.parent==root and repo.name in ('app-refresh-1204','app-refresh-1205')
 folder=repo/'IntRuoyiFronted/.runtime/pqc-inspection-ui';assert folder.resolve().is_relative_to(repo)
 for parent in (repo,repo/'IntRuoyiFronted',folder.parent,folder):
  assert not parent.is_symlink() and not getattr(parent.lstat(),'st_file_attributes',0)&0x400
 _consumers(repo)
 assert {p.name for p in folder.iterdir()}=={p['name'] for p in record['files']}
 for entry in record['files']:
  p=folder/entry['name'];st=p.lstat();assert stat.S_ISREG(st.st_mode) and not getattr(st,'st_file_attributes',0)&0x400
  assert hashlib.sha256(p.read_bytes()).hexdigest()==entry['sha256']
  assert hashlib.sha256((Path(record['archive'])/p.name).read_bytes()).hexdigest()==entry['sha256']
 for entry in record['files']:
  p=folder/entry['name'];p.unlink();removed.append(str(p))
 folder.rmdir()
 if not list(folder.parent.iterdir()):folder.parent.rmdir()
(task/'fixture-artifact-removal.json').write_text(json.dumps(dict(status='PASS',files=removed,archivedBeforeRemoval=True),indent=2),encoding='utf8')
print(json.dumps(dict(status='PASS',removed=len(removed),archivesRetained=True)))
