import json,sys,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-prod-20261204/repaired-7e48ceecbf0a'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));p=r.profile('test')
assert p['host']=='172.30.30.58'
code='''import json,subprocess
from pathlib import Path
result={}
for name in ('/tmp','/opt','/opt/intruoyi','/var/lib/docker/intruoyi-releases','/root'):
 p=Path(name)
 if p.is_dir():result[name]=[{'name':f.name,'mtime':f.stat().st_mtime} for f in sorted(p.iterdir(),key=lambda f:f.stat().st_mtime,reverse=True)[:35]]
result['containers']=subprocess.check_output(['docker','ps','-a','--format','{{.ID}} {{.Names}} {{.Image}} {{.Status}}'],universal_newlines=True)
print(json.dumps(result))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=45)
assert v.returncode==0,'read-only listing failed'
j=json.loads(v.stdout);(out/'word-release-paths.private.json').write_text(json.dumps(j,indent=2),encoding='utf8');print(json.dumps(j))
