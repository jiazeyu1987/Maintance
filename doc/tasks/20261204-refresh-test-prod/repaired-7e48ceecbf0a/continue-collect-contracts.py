import json,sys,subprocess,sqlite3
from pathlib import Path
root=Path('C:/SpugHandoff/release')
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text(encoding='utf-8')))
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    job=json.loads(db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",('JOB-a511086a35',)).fetchone()[0])
assert job['status']=='succeeded'
r.operation_context.binding=(job,lambda:None)
p=r.profile('test');assert p['host']=='172.30.30.58'
code='import json\nfrom pathlib import Path\np=Path('+repr(p['stagingRoot']+'/2026-12-04-22-47-37')+')\nprint(json.dumps([json.loads(f.read_text()) for f in p.glob("database-contract-*.json")]))\n'
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=40)
assert v.returncode==0
j=json.loads(v.stdout)
Path(__file__).with_name('database-contract-receipts.json').write_text(json.dumps(j,indent=2),encoding='utf-8')
print(json.dumps(j))
