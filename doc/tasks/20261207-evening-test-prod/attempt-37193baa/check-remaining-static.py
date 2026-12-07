"""Fast actual regression of prior dependency-free failing tests on the new candidate."""
import hashlib
import json
import subprocess
from pathlib import Path

task=Path(__file__).resolve().parent
root=Path('C:/SpugHandoff/release')
app=root/'app-repaired-1207'
private=root/'private/repaired-test-prod-20261207'
pin=json.loads((task/'candidate-pin.json').read_text('utf-8'))
assert subprocess.check_output(['git','-C',str(app),'rev-parse','HEAD']).decode().strip()==pin['commit']
assert not subprocess.check_output(['git','-C',str(app),'status','--porcelain']).strip()
tests=['tests/e2e/mes-scheduler-seven-issues-visibility-static.spec.cjs','tests/e2e/mes-scheduling-stage5-frontend-split-static.spec.js']
command=['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--test','--test-reporter=tap',*tests]
log=private/'remaining-static.log'
with log.open('xb') as stream:
    result=subprocess.run(command,cwd=app/'IntRuoyiFronted',stdout=stream,stderr=subprocess.STDOUT,timeout=60)
text=log.read_text('utf-8')
report=dict(commit=pin['commit'],status='PASS' if result.returncode==0 else 'BLOCKED',exitCode=result.returncode,command=command,
            logSha256=hashlib.sha256(log.read_bytes()).hexdigest(),summary=[line for line in text.splitlines() if line.startswith(('# tests','# pass','# fail','# skipped'))])
(task/'remaining-static-result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
raise SystemExit(result.returncode)
