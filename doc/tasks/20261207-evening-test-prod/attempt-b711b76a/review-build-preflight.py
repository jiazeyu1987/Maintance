"""Bind explicit two-target scope to actual diagnostics; retain failed full report."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
private=root/'private/validated-test-prod-20261207'
sys.path.insert(0,str(root/'mt-validated-1207/ops/spug/release-center'))
from state_store import read_state
from release_precheck import base_images,tool
state=read_state(root/'state/state.sqlite3')
receipt=json.loads((private/'build-preflight-submission.json').read_text('utf-8'))
job=next(j for j in state['jobs'] if j['id']==receipt['id'])
assert job['status']=='failed' and job['action']=='check-prerequisites'
checks=job['result']['checks'];by_id={row['id']:row for row in checks}
excluded=[row for row in checks if row['id'].startswith('backup-')]
assert excluded
rechecked={key for key in ('docker','base-images') if by_id[key]['status']!='passed'}
required=[row for row in checks if not row['id'].startswith('backup-') and row['id'] not in rechecked]
assert all(row['status']=='passed' for row in required)
assert {env+'-'+suffix for env in ('test','prod') for suffix in ('ssh','health','storage','writers','recovery','startup','acceptance')} <= set(by_id)
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
def run(command,timeout):
    result=subprocess.run(command,capture_output=True,timeout=timeout)
    assert result.returncode==0,'Local tool recheck failed'
    return result.stdout
executor=SimpleNamespace(c=config,run=run)
docker=tool(executor,'docker',['info','--format','{{.ServerVersion}}']) if 'docker' in rechecked else by_id['docker']
images=base_images(executor) if 'base-images' in rechecked else by_id['base-images']
report=dict(status='PASS',scope=['test','prod'],commit=job['payload']['commit'],originalJob=job['id'],
            originalStatus=job['status'],passedChecks=[row['id'] for row in required],
            docker=docker,baseImages=images,
            excludedChecks=[dict(id=row['id'],status=row['status']) for row in excluded],
            rationale='User requested test and production only. Audit-server live deployment readiness remains failed and unapproved. Build uses the existing registered audit ledger for immutable history validation; no audit-server operation or baseline rewrite is permitted.')
(task/'build-scope-preflight.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
