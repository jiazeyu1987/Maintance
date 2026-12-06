import json,sys,subprocess
from pathlib import Path
ROOT=Path('C:/SpugHandoff/release');TASK=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
plan=json.loads((TASK/'plan.json').read_text('utf8'));result=json.loads((TASK/'result.json').read_text('utf8'))
assert result['status']=='PASS' and len(result['removed'])==len(plan['files']) and result['totalBytes']==plan['totalBytes']
r=Runtime(json.loads((ROOT/'executor.private.json').read_text('utf8')));p=r.profile('test');assert p['host']=='172.30.30.58'
o=r.observe('test');assert o['releaseTag']==plan['currentReleaseTag'] and o['backendHealth']['status']=='UP' and o['frontendHttpStatus']==200 and o['maintenance'] is False
assert not o.get('runtimeOpeningPending') and not o.get('backupSourceBindingPending')
code='plan='+repr(plan)+'\n'+'''
import json,shutil
from pathlib import Path
for row in plan['files']:assert not (Path(row['root'])/row['relative']).exists()
for row in plan['protectedFiles']:
 s=Path(row['path']).lstat()
 assert dict(bytes=s.st_size,inode=s.st_ino,device=s.st_dev,mtimeNs=s.st_mtime_ns,nlink=s.st_nlink)==row['identity']
print(json.dumps(dict(deletedFilesAbsent=True,protectedFilesUnchanged=True,disk=shutil.disk_usage('/var/lib/docker')._asdict())))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=60)
assert v.returncode==0,'Independent file verification failed'
report=dict(status='PASS',host=p['host'],releaseTag=o['releaseTag'],backendHealth='UP',frontendHttpStatus=200,maintenance=False,removedFiles=len(result['removed']),removedVersions=len(set(x['releaseTag'] for x in plan['files'])),removedBytes=result['totalBytes'],**json.loads(v.stdout))
(TASK/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf8');print(json.dumps(report))
