import hashlib
import json
from pathlib import Path
import sys

root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
private=root/'private/final-test-prod-20261208'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
state=read_state(root/'state/state.sqlite3')
submission=json.loads((private/'build-build-menu-rechecked-submission.json').read_text('utf-8'))
job=next(j for j in state['jobs'] if j['id']==submission['id'])
completion=job
if job['status']=='failed':
    resumed=json.loads((private/'build-resume-submission.json').read_text('utf-8'))
    completion=next(j for j in state['jobs'] if j['id']==resumed['id'])
    assert completion['status']=='succeeded' and completion['originalBuildJobId']==job['id']
    assert job['resolution']['jobId']==completion['id'] and completion['releaseTag']==job['releaseTag']
else:
    assert job['status']=='succeeded'
proof=job["buildWorktreeCleanup"]
assert proof["status"] in ("passed", "pending")
if proof["status"]=="pending":
    from types import SimpleNamespace
    from build_cleanup_state import validate_pending
    config=json.loads((root/"executor.private.json").read_text("utf-8-sig"))
    validate_pending(SimpleNamespace(c=config),job)
pin=json.loads((task/'candidate-pin.json').read_text('utf-8'))
package=next(p for p in state['packages'] if p['releaseTag']==job['releaseTag'])
assert package['stage']=='built' and package['gitCommit']==pin['commit']
folder=root/'state/packages'/package['releaseTag']
manifest=json.loads((folder/'manifest.json').read_text('utf-8'))
assert manifest['gitCommit']==pin['commit'] and manifest['releaseTag']==package['releaseTag']
assert hashlib.sha256((folder/'manifest.json').read_bytes()).hexdigest()==package['manifestSha256']
for key in ('packageSha256','manifestSha256'):
    assert package[key]==job['sealedPackage'][key]
report={key:package[key] for key in ('releaseTag','gitCommit','packageSha256','manifestSha256')}
report.update(status='PASS',buildJob=job['id'],completionJob=completion['id'],originalBuildStatus=job['status'],buildWorktreeCleanup=job['buildWorktreeCleanup'])
(task/'package-pin.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
