import json,sqlite3,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    j=json.loads(db.execute("SELECT j.value FROM release_state,json_each(payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(sys.argv[1],)).fetchone()[0])
assert j.get('releaseTag')=='2026-12-06-02-11-47'
print(json.dumps({k:j.get(k) for k in ('id','action','status','currentStep','error','finishedAt')},ensure_ascii=False))
print(json.dumps(j.get('logs',[])[-3:],ensure_ascii=False))
(root/'private/refresh-test-prod-20261206'/('job-'+j['id']+'.json')).write_text(json.dumps(j,indent=2),encoding='utf8')
