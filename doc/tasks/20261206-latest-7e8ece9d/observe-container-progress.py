"""Only emit runtime state and startup markers, never container env or raw logs."""
import json, subprocess, sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
env=sys.argv[1];assert env in ('test','prod')
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));p=r.profile(env)
assert p['host']=={'test':'172.30.30.58','prod':'172.30.30.57'}[env]
code='import json,subprocess\nnames='+repr({k:p[k] for k in ('backend','frontend','database','redis','minio')})+'''
for role,name in names.items():
 info=json.loads(subprocess.check_output(['docker','inspect',name]))[0]
 s=info['State']
 result=dict(role=role,status=s['Status'],running=s['Running'],exitCode=s['ExitCode'],oom=s['OOMKilled'],startedAt=s['StartedAt'],restartCount=info['RestartCount'])
 if role=='backend':
  output=subprocess.run(['docker','logs','--tail','120',name],stdout=subprocess.PIPE,stderr=subprocess.STDOUT).stdout.decode('utf8',errors='replace')
  result['markers']={m:output.count(m) for m in ('ERROR','Exception','Started Yudao','Tomcat started','HikariPool','Flyway','Quartz')}
 print(json.dumps(result))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=40)
assert v.returncode==0,'Container observation failed'
print(v.stdout.decode('utf8'))
