"""Verify the frozen source against current registered and sealed history."""
import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

root=Path('C:/SpugHandoff/release')
worktree=root/'app-latest-7e8ece9d'
maintenance=root/'mt-latest-7e8ece9d'
sys.path[:0]=[str(maintenance),str(maintenance/'ops/spug/release-center')]
from intruoyi_build import migration_inputs, historical_integrity, historical_package_integrity, target_input_plan
expected=sys.argv[1]
assert len(expected)==40 and all(c in '0123456789abcdef' for c in expected)
task=Path(__file__).parent
assert subprocess.check_output(['git','-C',str(worktree),'rev-parse','HEAD']).decode().strip()==expected
assert not subprocess.check_output(['git','-C',str(worktree),'status','--porcelain','--untracked-files=all']).strip()
report=dict(commit=expected,status='BLOCKED',tests={},targets={},errors=[])
for name in ['scripts.preflight.test_release_source_registration']:
    run=subprocess.run([sys.executable,'-X','utf8','-B','-m','unittest',name],cwd=worktree,capture_output=True)
    (task/(name.rsplit('.',1)[1]+'.log')).write_bytes(run.stdout+run.stderr)
    report['tests'][name]=run.returncode
    if run.returncode:
        report['errors'].append('Source registration test failed: '+name)
try:
    migrations,references,artifacts=migration_inputs(worktree)
    report['migrationCount']=len(migrations)
    with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
        environments=json.loads(db.execute("SELECT json_extract(payload,'$.environments') FROM release_state WHERE id=1").fetchone()[0])
    # Local registered histories only; no production or backup server access.
    for env in ('test','prod','backup'):
        records=environments[env]['ledgerRecords']
        historical_integrity(migrations,records)
        plan=target_input_plan(migrations,records,env)
        report['targets'][env]=dict(apply=[x['migrationId'] for x in plan['items'] if x['action']=='APPLY'])
    old=root/'state/packages/2026-12-06-02-11-47/manifest.json'
    historical_package_integrity(migrations,references,json.loads(old.read_text(encoding='utf-8')))
    report['previousManifestSha256']=hashlib.sha256(old.read_bytes()).hexdigest()
except Exception as exc:
    report['errors'].append(str(exc))
if not report['errors']:
    report['status']='PASS'
(task/'candidate-preflight.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
assert not report['errors'],'Candidate rejected before build'
