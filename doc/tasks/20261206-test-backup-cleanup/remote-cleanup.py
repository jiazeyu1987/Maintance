import os,fcntl,stat,shutil,time
from pathlib import Path
import artifact_files as a
base=Path(profile['stagingRoot']);assert base==Path('/var/lib/docker/intruoyi-release-workflow/test/packages')
a.safe_file(base,'.cleanup')
def emit(value):print(json.dumps(value),flush=True)
def identity(path):
 s=path.lstat();return dict(bytes=s.st_size,inode=s.st_ino,device=s.st_dev,mtimeNs=s.st_mtime_ns,nlink=s.st_nlink)
def scan():
 a.verify_cleanup_runtime(profile,payload);a.assert_cleanup_idle(base,payload)
 held=set(payload['protectedTags'])|{payload['currentReleaseTag']}
 # Keep both most recent actual recovery points in addition to all controller holds.
 points=[]
 for e in payload['entries']:
  root=a.cleanup_root(base,e)
  if (root/'recovery-record.private.json').is_file():points.append((e['manifest']['releaseTag'],root))
 recent=sorted(points,key=lambda x:x[0],reverse=True)[:2]
 held.update(tag for tag,path in recent)
 files=[];retained=[];protected=[]
 mounts=a.docker_inventory()[2]
 for e in payload['entries']:
  root=a.cleanup_root(base,e);tag=e['manifest']['releaseTag']
  if not root.exists():continue
  if tag in held or tag>=payload['currentReleaseTag']:
   retained.append(dict(root=str(root),reason='current/recent recovery/controller protection'))
   for f in root.iterdir():
    if f.is_file():protected.append(dict(path=str(f),identity=identity(f)))
   continue
  if any(root.glob('recovery-JOB-*')):
   retained.append(dict(root=str(root),reason='historical recovery incident; entire group retained'));continue
  if not (root/'recovery-record.private.json').exists() and any(root.glob('recovery*')):
   retained.append(dict(root=str(root),reason='recovery ownership missing'));continue
  rows=a.inventory(root,e['manifest'],e['manifestSha256'],e['packageSha256'],recovery=True,recovery_jobs=e['ownerJobIds'])
  if any(x.get('retainedReason') or x.get('unmeasured') for x in rows):
   retained.append(dict(root=str(root),reason='manifest/recovery ownership incomplete'));continue
  for row in rows:
   f=a.safe_file(root,row['relative']);s=f.lstat()
   assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_dev==base.stat().st_dev
   assert not a.mounted(f,mounts)
   files.append(dict(root=str(root),releaseTag=tag,**row,identity=identity(f)))
 return dict(host='172.30.30.58',currentReleaseTag=payload['currentReleaseTag'],protectedTags=sorted(held),files=files,protectedFiles=protected,retained=retained,totalBytes=sum(x['bytes'] for x in files),freeBefore=shutil.disk_usage(str(base)).free)
lockpath=a.safe_file(base,'runtime-operation.lock')
with lockpath.open('r') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 plan=scan()
 if mode=='plan':emit(dict(event='result',value=plan))
 else:
  assert mode=='apply'
  assert plan['files']==approved['files'] and plan['protectedTags']==approved['protectedTags'] and plan['protectedFiles']==approved['protectedFiles'],'Plan changed'
  receipt=a.safe_file(base,'.cleanup/20261206-test-backup-cleanup.json');assert not receipt.exists()
  result=dict(status='running',currentReleaseTag=plan['currentReleaseTag'],freeBefore=plan['freeBefore'],removed=[],retained=plan['retained'],totalBytes=0)
  from operation_journal import write
  write(receipt,result)
  for row in plan['files']:
   path=a.safe_file(Path(row['root']),row['relative'])
   a.verify_cleanup_runtime(profile,payload);a.assert_cleanup_idle(base,payload)
   assert identity(path)==row['identity'] and not a.mounted(path,a.docker_inventory()[2])
   result['pending']=dict(path=str(path),sha256=row['sha256']);write(receipt,result)
   emit(dict(event='checking',path=str(path),bytes=row['bytes']))
   a.remove_file(row['root'],row)
   result['removed'].append(dict(path=str(path),bytes=row['bytes'],sha256=row['sha256']));result['totalBytes']+=row['bytes'];result.pop('pending');write(receipt,result)
   emit(dict(event='removed',path=str(path),totalBytes=result['totalBytes']))
  for row in plan['protectedFiles']:assert identity(Path(row['path']))==row['identity']
  a.verify_cleanup_runtime(profile,payload)
  result.update(status='PASS',protectedFilesUnchanged=True,freeAfter=shutil.disk_usage(str(base)).free)
  result['freeDelta']=result['freeAfter']-result['freeBefore'];write(receipt,result)
  emit(dict(event='result',value=result))
