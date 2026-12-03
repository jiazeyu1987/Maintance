import hashlib,json
from pathlib import Path
root=Path('C:/SpugHandoff/release')
out=root/'private/promote-223951-20261203'
old=root/'private/promote-013436-20261130'
recent=root/'private/refresh-test-20261202'
assert out.is_dir()
for name in ('actions.py','prod-progress.py','prod-open-progress.py','prod-final-runtime.py','drain-poll.py'):
    text=(old/name).read_text(encoding='utf-8').replace('promote-013436-20261130','promote-223951-20261203')
    if name=='actions.py':
        start=text.index(" import sqlite3\n")
        end=text.index("elif mode=='sql':")
        text=text[:start]+''' import sqlite3
 with sqlite3.connect((base/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
  v={key:[json.loads(row[0]) for row in db.execute("SELECT j.value FROM release_state s,json_each(s.payload,?) j WHERE s.id=1 AND (json_extract(j.value,'$.releaseTag')=? OR json_extract(j.value,'$.status') IN ('queued','running'))",('$.'+key,'2026-12-02-22-39-51'))] for key in ('jobs','packages')}
 (out/'state.json').write_text(json.dumps(v,indent=2),encoding='utf-8')
 print(json.dumps([{k:j.get(k) for k in ('id','action','status','releaseTag','currentStep','error')} for j in v['jobs']]))
'''+text[end:]
        text=text.replace("data=json.dumps(payload).encode();path='/actions/'+action", "assert action in ('check-prerequisites','promote-prod','accept-prod') and payload['releaseTag']=='2026-12-02-22-39-51'\n  assert r.profile('prod')['host']=='172.30.30.57'\n  assert not (out/(action+'-submission.json')).exists(), 'Review existing submission first'\n  data=json.dumps(payload).encode();path='/actions/'+action")
    (out/name).write_text(text,encoding='utf-8')
scheduler=(recent/'scheduler-control.cjs').read_text(encoding='utf-8').replace("environment!=='test'","environment!=='prod'").replace('audit-20261202','promote-20261203')
(out/'scheduler-control.cjs').write_text(scheduler,encoding='utf-8')
for folder,port in [('pages-prod',8081),('pages-prod-maintenance',38084),('pages-prod-baseline',8081)]:
    dest=out/folder;dest.mkdir(exist_ok=True)
    text=(recent/'pages-test/menu-page-check.cjs').read_text(encoding='utf-8').replace('172.30.30.58:8081','172.30.30.57:'+str(port)).replace("environment:'test'","environment:'prod'")
    (dest/'menu-page-check.cjs').write_text(text,encoding='utf-8')
    if folder!='pages-prod-baseline':
        (dest/'print-page-check.cjs').write_text((old/folder/'print-page-check.cjs').read_text(encoding='utf-8'),encoding='utf-8')
tag='2026-12-02-22-39-51'
for action in ('check-prerequisites','promote-prod'):
    payload=dict(releaseTag=tag,requestId='promote-223951-20261203-'+action)
    if action=='check-prerequisites':payload['operation']='promote-prod'
    (out/(action+'.json')).write_text(json.dumps(payload),encoding='utf-8')
pins=[dict(path=str(f.relative_to(out)),sha256=hashlib.sha256(f.read_bytes()).hexdigest()) for f in out.rglob('*') if f.suffix in ('.py','.cjs')]
Path(__file__).with_name('helper-pins.json').write_text(json.dumps(pins,indent=2),encoding='utf-8')
print('Prepared isolated helpers; no action submitted.')
