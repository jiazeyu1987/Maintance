import json,sqlite3,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
out=root/'private/promote-223951-20261203'
out.mkdir(exist_ok=True)
tag='2026-12-02-22-39-51'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    state={}
    for key in ('jobs','packages'):
        state[key]=[json.loads(row[0]) for row in db.execute("SELECT j.value FROM release_state s,json_each(s.payload,?) j WHERE s.id=1 AND (json_extract(j.value,'$.releaseTag')=? OR json_extract(j.value,'$.status') IN ('running','queued'))",('$.'+key,tag))]
(out/'state.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
print('JOBS',json.dumps([{k:j.get(k) for k in ('id','action','status','releaseTag','currentStep','target')} for j in state['jobs']]))
print('PACKAGES',json.dumps([{k:p.get(k) for k in ('releaseTag','stage','packageSha256','manifestSha256','technicalVerification')} for p in state['packages']]))
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime
config=json.loads((root/'executor.private.json').read_text(encoding='utf-8'))
runtime=Runtime(config)
for env,host in [('test','172.30.30.58'),('prod','172.30.30.57')]:
    assert runtime.profile(env)['host']==host
    observed=runtime.observe(env)
    (out/(env+'-observe.json')).write_text(json.dumps(observed,indent=2),encoding='utf-8')
    print(env,json.dumps({k:observed.get(k) for k in ('releaseTag','backendHealth','frontendHttpStatus','maintenance','runtimeOpeningPending','backupSourceBindingPending')}),flush=True)
print('POLICY',json.dumps({k:config.get(k) for k in ('runtimeKind','deploymentPolicy','technicalVerification')}))
