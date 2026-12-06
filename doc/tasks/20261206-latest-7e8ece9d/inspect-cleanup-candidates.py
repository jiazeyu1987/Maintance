"""Local read-only retention audit. No remote cleanup is performed."""
import json,sqlite3,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/latest-7e8ece9d-20261206'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from post_release_cleanup import protected_tags
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
 state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
held=protected_tags(state)
rows=[]
for p in state['packages']:
 if p['releaseTag'] in ('2026-11-29-21-58-55','2026-11-28-00-48-31','2026-12-06-02-11-47'):
  rows.append(dict(releaseTag=p['releaseTag'],stage=p['stage'],held=p['releaseTag'] in held,packageSha256=p['packageSha256'],manifestSha256=p['manifestSha256'],localDirectory=p['directory'],jobs=[dict(id=j['id'],action=j['action'],status=j['status'],resolved=bool(j.get('resolution'))) for j in state['jobs'] if j.get('releaseTag')==p['releaseTag']]))
(out/'retention-candidates.private.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
print(json.dumps(rows))
print(json.dumps(dict(unheldPackages=[dict(releaseTag=p['releaseTag'],stage=p['stage']) for p in state['packages'] if p['releaseTag'] not in held])))
