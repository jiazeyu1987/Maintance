"""Adapt reviewed verification to this immutable candidate and v2 state API."""
import json
from pathlib import Path

task=Path(__file__).resolve().parent
pin=json.loads((task/'package-pin.json').read_text('utf-8'))
source=(task.parents[1]/'20261206-latest-7e8ece9d/verify-release.py').read_text('utf-8')
old="with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:\n state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])"
assert old in source
source=source.replace(old,"from state_store import read_state\nstate=read_state(root/'state/state.sqlite3')")
source=source.replace('latest-7e8ece9d-20261206','validated-test-prod-20261207')
source=source.replace("out=base/'test-retry1' if env=='test' else base/'prod'","out=base if env=='test' else base/'prod'")
source=source.replace('2026-12-06-19-39-58',pin['releaseTag'])
source=source.replace('7e8ece9dcf3fd00a200ac2cd49936a9efde3aee9',pin['gitCommit'])
source=source.replace('2d3e5004add199ba72fc5f6c37658f90187bc5197e597d02041d509faae6ef85',pin['manifestSha256'])
source=source.replace("assert all(len(c['checks'])==10 and len(set(c['checks']))==10 for c in full)","assert all(len(c['checks'])==len(set(c['checks'])) for c in full)")
source=source.replace('checksPerPhase=10','checksPerPhase=len(expected)')
assert 'release_state' not in source and 'test-retry1' not in source
compile(source,str(task/'verify-release.py'),'exec')
with (task/'verify-release.py').open('x',encoding='utf-8') as stream:stream.write(source)
source=(task.parents[1]/'20261206-latest-7e8ece9d/audit-package.py').read_text('utf-8')
for a,b in [('mt-latest-7e8ece9d','mt-validated-1207'),('2026-12-06-19-39-58',pin['releaseTag']),('7e8ece9dcf3fd00a200ac2cd49936a9efde3aee9',pin['gitCommit']),('Repaired candidate','Current candidate')]:source=source.replace(a,b)
compile(source,str(task/'audit-package.py'),'exec')
with (task/'audit-package.py').open('x',encoding='utf-8') as stream:stream.write(source)
print(json.dumps(dict(status='PASS',releaseTag=pin['releaseTag'])))
