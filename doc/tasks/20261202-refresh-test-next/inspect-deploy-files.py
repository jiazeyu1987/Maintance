import json,subprocess,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-20261202'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text(encoding='utf-8')));p=r.profile('test')
assert p['host']=='172.30.30.58'
tag='2026-12-02-22-39-51'
source='import json\nfrom pathlib import Path\nroot=Path('+repr(p['stagingRoot'])+')/'+repr(tag)+'''\n
names=['application-before-stop.private.json','recovery-record.private.json','deployment-pending.json','business-opened.private.json','deployment-progress.private.json']
result={'markers':{n:(root/n).exists() for n in names},'contracts':[]}
result['artifacts']=[dict(name=f.name,bytes=f.stat().st_size) for f in root.iterdir() if f.is_file() and (f.name.startswith('recovery-volume-') or f.name.endswith('.sql.gz'))]
for f in sorted(root.glob('database-contract-*.json')):
    v=json.loads(f.read_text(encoding='utf-8'))
    result['contracts'].append(dict(file=f.name,proof=v))
print(json.dumps(result))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(source),capture_output=True,timeout=40)
assert v.returncode==0,'Test deployment evidence read failed'
data=json.loads(v.stdout)
(out/'deployment-contracts.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
print(json.dumps(dict(markers=data['markers'],artifacts=data['artifacts'],contractFiles=[x['file'] for x in data['contracts']])))
