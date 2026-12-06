"""Bind successful regression reports to the exact clean release commit."""
import json,subprocess
from pathlib import Path
task=Path(__file__).resolve().parent;root=Path('C:/SpugHandoff/release')
commit=json.loads((task/'candidate-pin.json').read_text('utf8'))['commit']
reports={name:json.loads((task/(name+'-result.json')).read_text('utf8')) for name in ['backend','frontend']}
assert all(r['commit']==commit and r['exitCode']==0 and r['complete'] for r in reports.values())
pre=json.loads((task/'candidate-preflight.json').read_text('utf8'));assert pre['commit']==commit and pre['status']=='PASS'
assert not subprocess.check_output(['git','-C',str(root/'app-latest-7e8ece9d'),'status','--porcelain']).strip()
(task/'final-validation.json').write_text(json.dumps(dict(status='PASS',commit=commit,reports=reports),indent=2),encoding='utf8')
old=task.parent/'20261206-refresh-test-prod'
s=(old/'submit-build.py').read_text('utf8').replace('app-refresh-1206','app-latest-7e8ece9d').replace('mt-refresh-1206','mt-latest-7e8ece9d').replace('refresh-test-prod-20261206','latest-7e8ece9d-20261206')
(task/'submit-build.py').write_text(s,encoding='utf8')
print('Exact-source validation PASS; build helper prepared, no submission yet')
