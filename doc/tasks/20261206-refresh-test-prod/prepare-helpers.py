"""Prepare scoped validation helpers; never execute copied deployment actions."""
from pathlib import Path
import subprocess, json
task=Path(__file__).parent
old=task.parent/'20261204-refresh-test-prod'
out=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261206')
out.mkdir(exist_ok=True)
for name in ('preflight-candidate.py','check-test-target.py'):
    source=(old/'final-d7a029af8'/name).read_text('utf8').replace('app-refresh-1205','app-refresh-1206').replace('mt-refresh-1205','mt-refresh-1206')
    (task/name).write_text(source,encoding='utf8')
source=(old/'latest-20fa2d04b/install-frontend.py').read_text('utf8').replace('app-refresh-1205','app-refresh-1206').replace('mt-refresh-1205','mt-refresh-1206').replace('refresh-test-prod-20261204/latest-20fa2d04b','refresh-test-prod-20261206').replace("=='20fa2d04b75a66c4a6343313032a1438552a13d2'", "==json.loads(Path(__file__).with_name('candidate-pin.json').read_text('utf8'))['commit']").replace("'--package-import-method=hardlink'", "'--package-import-method=copy'")
(task/'install-frontend.py').write_text(source,encoding='utf8')
print('Prepared preflight and dependency helpers; independent dependency copies avoid prior shared executable cleanup lock.')
