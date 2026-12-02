import json, sqlite3, sys
from pathlib import Path
root = Path('C:/SpugHandoff/release')
sys.path.insert(0, str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro', uri=True) as db:
    rows = db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.status') IN ('running','queued')")
    print('ACTIVE', json.dumps([{k:j.get(k) for k in ('id','action','status','releaseTag','currentStep')} for j in map(lambda r:json.loads(r[0]), rows)]))
config=json.loads((root/'executor.private.json').read_text(encoding='utf-8'))
r=Runtime(config)
assert r.profile('test')['host']=='172.30.30.58'
v=r.observe('test')
print('TEST',json.dumps({k:v.get(k) for k in ('releaseTag','backendHealth','frontendHttpStatus','maintenance','runtimeOpeningPending')}))
