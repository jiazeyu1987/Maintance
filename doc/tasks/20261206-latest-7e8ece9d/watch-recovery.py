import json,sqlite3
from pathlib import Path
root=Path('C:/SpugHandoff/release')
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    rows=db.execute("SELECT value FROM release_state,json_each(payload,'$.jobs') WHERE json_extract(value,'$.releaseTag')=?",('2026-12-06-19-39-58',))
    jobs=[json.loads(r[0]) for r in rows]
for j in jobs:
    (root/'private/latest-7e8ece9d-20261206'/('job-'+j['id']+'.json')).write_text(json.dumps(j,indent=2),encoding='utf8')
    print(json.dumps({k:j.get(k) for k in ('id','status','resolution','currentStep','error','buildWorktreeCleanup')}))
    print(json.dumps(j.get('logs',[])[-2:]))
