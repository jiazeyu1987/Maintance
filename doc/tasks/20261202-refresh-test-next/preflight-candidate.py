"""Read-only candidate checks before dispatching the build worker."""
import json, sqlite3, subprocess, sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
worktree=root/'refresh-test-20261202'
src=root/'source'
sys.path[:0]=[str(src),str(src/'ops/spug/release-center')]
from intruoyi_build import migration_inputs, historical_integrity, historical_package_integrity, target_input_plan
expected=sys.argv[1]
assert subprocess.check_output(['git','-C',str(worktree),'rev-parse','HEAD']).decode().strip()==expected
assert not subprocess.check_output(['git','-C',str(worktree),'status','--porcelain','--untracked-files=all']).strip()
test=subprocess.run([sys.executable,'-X','utf8','-B','-m','unittest','scripts.preflight.test_release_source_registration','scripts.preflight.test_profile_signature_target_preflight'],cwd=worktree,capture_output=True)
Path(__file__).with_name('source-tests.log').write_bytes(test.stdout+test.stderr)
assert test.returncode==0,'Source registration/preflight tests failed; inspect source-tests.log'
migrations,references,artifacts=migration_inputs(worktree)
report=dict(commit=expected,migrationCount=len(migrations),targets={},errors=[])
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    environments=json.loads(db.execute("SELECT json_extract(payload,'$.environments') FROM release_state WHERE id=1").fetchone()[0])
for env in ('test','prod','backup'):
    records=environments[env]['ledgerRecords']
    try:
        historical_integrity(migrations,records)
        plan=target_input_plan(migrations,records,env)
        report['targets'][env]=dict(apply=[x['migrationId'] for x in plan['items'] if x['action']=='APPLY'])
    except Exception as e:
        report['errors'].append(env+': '+str(e))
previous=json.loads((root/'state/packages/2026-12-02-16-34-34/manifest.json').read_text(encoding='utf-8'))
try:
    historical_package_integrity(migrations,references,previous)
except Exception as e:
    report['errors'].append(str(e))
Path(__file__).with_name('candidate-preflight.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
assert not report['errors'],'Candidate blocked before build'
