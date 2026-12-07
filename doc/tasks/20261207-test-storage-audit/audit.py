import json,sys,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));p=r.profile('test');assert p['host']=='172.30.30.58'
code='profile='+repr(p)+'\n'+(task/'audit-remote.py').read_text('utf8')
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=420)
assert v.returncode==0,v.stderr.decode('utf8',errors='replace')[-2000:]
result=json.loads(v.stdout);(task/'audit.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(result,ensure_ascii=False))
