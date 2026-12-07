"""Rerun the two browser-dependent files only after official installation succeeds."""
import hashlib
import json
from pathlib import Path
import subprocess

task = Path(__file__).resolve().parent
app = Path('C:/SpugHandoff/release/app-repaired-1207')
private = Path('C:/SpugHandoff/release/private/repaired-test-prod-20261207')
install = json.loads((task / 'browser-install-routed-result.json').read_text(encoding='utf-8'))
assert install['exitCode'] == 0 and install['executableExists']
pin = json.loads((task / 'candidate-pin.json').read_text(encoding='utf-8'))['commit']
assert subprocess.check_output(['git', '-C', str(app), 'rev-parse', 'HEAD']).decode().strip() == pin
assert not subprocess.check_output(['git', '-C', str(app), 'status', '--porcelain']).strip()
command = ['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe', '--test', '--test-reporter=tap', 'tests/unit/dcc-controlled-upload-preview-runtime.test.cjs', 'tests/unit/frontline-pqc-inspection-type-selector.test.cjs']
log = private / 'browser-tests-after-install.log'
with log.open('xb') as output:
    run = subprocess.run(command, cwd=app / 'IntRuoyiFronted', stdout=output, stderr=subprocess.STDOUT, timeout=180)
raw = log.read_bytes()
summary = [line for line in raw.decode('utf-8').splitlines() if line.startswith(('# tests', '# pass', '# fail', '# skipped'))]
result = {'commit': pin, 'command': command, 'exitCode': run.returncode, 'logSha256': hashlib.sha256(raw).hexdigest(), 'summary': summary, 'scope': 'two browser-dependent test files; does not supersede other frontend failures'}
result['status'] = 'PASS' if run.returncode == 0 and '# fail 0' in summary and '# skipped 0' in summary else 'BLOCKED'
(task / 'browser-tests-result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False))
raise SystemExit(run.returncode)
