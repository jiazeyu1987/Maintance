"""Verify the unchanged stable executor after all owned worktrees are removed."""
import json
from pathlib import Path
import psutil
from datetime import datetime, timezone

task = Path(__file__).resolve().parent
for name in ('app-evening-1207', 'mt-evening-1207', 'app-repaired-1207',
             'mt-repaired-1207', 'app-validated-1207', 'mt-validated-1207'):
    proof = json.loads((task / (name + '-cleanup.json')).read_text(encoding='utf-8'))
    assert proof['status'] == 'passed' and not proof['registeredAfter'] and not proof['physicalPathExists']
    assert not (Path('C:/SpugHandoff/release') / name).exists()
assert not (task / 'local-frontend-restart.json').exists(), 'Frontend restart requires explicit restoration evidence review'
process = psutil.Process(66224)
assert process.create_time() == 1796635286.079358
directory = Path(process.cwd())
assert directory.resolve() == Path('C:/SpugHandoff/release/source/ops/spug/release-center').resolve()
report = {'status': 'PASS', 'observedAt': datetime.now(timezone.utc).isoformat(),
          'executorPid': process.pid, 'created': process.create_time(), 'cwd': str(directory),
          'sourceStable': True, 'ownedTemporaryConsoleChanges': False, 'local8081Modified': False,
          'scope': 'This task did not stop/restart the stable executor or local 8081 frontend; other tasks processes are excluded.'}
(task / 'console-closeout.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report))
