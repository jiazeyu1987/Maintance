import json,sqlite3
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/latest-7e8ece9d-20261206'
request='latest-7e8ece9d-20261206-build-7e8ece9dcf3f'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    rows=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.requestId')=?",(request,))
    jobs=[json.loads(r[0]) for r in rows]
assert len(jobs)<=1
for j in jobs:
    (out/('job-'+j['id']+'.json')).write_text(json.dumps(j,indent=2),encoding='utf8')
    print(json.dumps({k:j.get(k) for k in ('id','action','status','releaseTag','message','error','updatedAt')}))
    logs=j.get('logs',[])
    print(json.dumps(logs[-4:]))
if not jobs:print('No matching accepted job observed yet; do not resubmit')
