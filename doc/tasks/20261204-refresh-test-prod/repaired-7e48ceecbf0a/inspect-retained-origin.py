import json, sys, subprocess
from pathlib import Path
root = Path('C:/SpugHandoff/release')
out = root / 'private/refresh-test-prod-20261204/repaired-7e48ceecbf0a'
sys.path.insert(0, str(root / 'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime, ssh_source_bytes
r = Runtime(json.loads((root / 'executor.private.json').read_text('utf8')))
p = r.profile('test')
assert p['host'] == '172.30.30.58'
code = 'import json,subprocess,fcntl\nfrom pathlib import Path\np=' + repr(p) + '''
result={'containers':{}}
for name in (p['frontend'],'intruoyi-word-previous-2026-12-05-01-02-02'):
 c=json.loads(subprocess.check_output(['docker','inspect',name]))[0]
 result['containers'][name]={k:c[k] for k in ('Id','Name','Image','State','Mounts')}
 result['containers'][name]['restart']=c['HostConfig']['RestartPolicy']
common=Path(p.get('operationLockRoot',p['stagingRoot']))
lock=common/'runtime-operation.lock'
result['publicLock']=str(lock)
with lock.open('r+') as f:
 fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
 result['lockAvailable']=True
result['recoveryUnits']=subprocess.check_output(['systemctl','list-units','--all','--no-pager','--plain','intruoyi-service-recovery*'],universal_newlines=True)
result['recoveryUnitFiles']=subprocess.check_output(['systemctl','list-unit-files','--no-pager','intruoyi-service-recovery*'],universal_newlines=True)
result['recoveryProcesses']=subprocess.check_output(['pgrep','-af','[s]ervice_recovery'],universal_newlines=True) if subprocess.call(['pgrep','-f','[s]ervice_recovery'],stdout=subprocess.DEVNULL)==0 else ''
result['recoveryConfigExists']=Path('/etc/intruoyi-service-recovery/test.json').exists()
result['profileKeys']=sorted(p)
print(json.dumps(result))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=45)
assert v.returncode == 0, 'Read-only origin/lock inspection failed: '+v.stderr.decode('utf8',errors='replace')[-500:]
j=json.loads(v.stdout)
(out/'retained-origin.private.json').write_text(json.dumps(j,indent=2),encoding='utf8')
print(json.dumps(j))
