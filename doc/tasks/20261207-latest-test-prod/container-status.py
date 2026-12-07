import json
from pathlib import Path
import subprocess
import sys

root=Path('C:/SpugHandoff/release');sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
env=sys.argv[1];assert env in ('test','prod')
r=Runtime(json.loads((root/'executor.private.json').read_text('utf-8-sig')));p=r.profile(env)
names={role:p[role] for role in ('backend','frontend','database','redis','minio')}
code='import json,subprocess\nnames='+repr(names)+'''
result={}
for role,name in names.items():
 value=json.loads(subprocess.check_output(['docker','inspect',name]))[0]
 result[role]=dict(image=value['Image'],status=value['State']['Status'],running=value['State']['Running'],startedAt=value['State']['StartedAt'],health=value['State'].get('Health',{}).get('Status'))
print(json.dumps(result))
'''
run=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=40)
assert run.returncode==0,'Container status read failed'
print(json.dumps(json.loads(run.stdout)))
