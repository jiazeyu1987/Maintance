"""Recheck actual staging capacity without changing the server or cleanup plan."""
import json,sqlite3,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')))
p=r.profile('test');assert p['host']=='172.30.30.58'
code='path='+repr(p['stagingRoot'])+'\nimport json,shutil\nprint(json.dumps(dict(freeBytes=shutil.disk_usage(path).free)))\n'
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=45)
assert v.returncode==0,'Read-only capacity verification failed'
d=json.loads(v.stdout)
d.update(observedAt=datetime.now(timezone.utc).isoformat(),host=p['host'],requiredBytes=p['minimumStagingFreeBytes'])
d['capacityGatePassed']=d['freeBytes']>=d['requiredBytes']
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    rows=db.execute("SELECT value FROM release_state,json_each(payload,'$.jobs') WHERE json_extract(value,'$.id') IN (?,?)",('JOB-fc02653259','JOB-f38ff606cd'))
    d['jobs']=[{k:j.get(k) for k in ('id','status','effectsStarted','resolution')} for j in [json.loads(x[0]) for x in rows]]
with (task/'space-blocker-checks.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(d)+'\n')
print(json.dumps(d))
