import json, sqlite3, sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    s=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
keys=('id','action','status','releaseTag','currentStep','createdAt','finishedAt')
print('JOBS',json.dumps([{k:j.get(k) for k in keys} for j in s.get('jobs',[]) if j.get('status') in ('running','queued') or j.get('releaseTag')=='2026-11-30-01-34-36'],ensure_ascii=False))
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime
r=Runtime(json.loads((root/'executor.private.json').read_text(encoding='utf-8')))
for env,host in [('test','172.30.30.58'),('prod','172.30.30.57')]:
    assert r.profile(env)['host']==host
    v=r.observe(env)
    print(env,json.dumps({k:v.get(k) for k in ('releaseTag','backendHealth','frontendHttpStatus','maintenance','runtimeOpeningPending')},ensure_ascii=False),flush=True)
