import json, sqlite3
from pathlib import Path
root=Path('C:/SpugHandoff/release')
out=root/'private/refresh-test-prod-20261206'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
jobs=[j for j in state['jobs'] if j.get('releaseTag')=='2026-12-06-02-11-47' or j.get('requestId','').startswith('refresh-test-prod-20261206')]
for j in jobs:
    print(json.dumps({k:j.get(k) for k in ('id','action','status','releaseTag','currentStep','error','finishedAt')},ensure_ascii=False))
    print(json.dumps(j.get('logs',[])[-3:],ensure_ascii=False))
    if j.get('requestId')=='refresh-test-prod-20261206-build-1cb7cb3f1ced':
        (out/'build-observed.json').write_text(json.dumps(j,indent=2),encoding='utf8')
        p=out/'build-submission.json'
        if not p.exists():
            p.write_text(json.dumps({k:j.get(k) for k in ('id','action','status','releaseTag','requestId')},indent=2),encoding='utf8')
