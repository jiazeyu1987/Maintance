"""Copy reviewed UI controls, never historical evidence or credentials."""
import hashlib
import json
from pathlib import Path
import subprocess

root=Path('C:/SpugHandoff/release')
prior=root/'private/latest-test-prod-20261207'
out=root/'private/validated-test-prod-20261207'
files=['scheduler-control.cjs','drain-poll.py','pages-test/menu-page-check.cjs',
       'prod/scheduler-control.cjs','prod/drain-poll.py','prod/pages-prod-acceptance/menu-page-check.cjs']
records=[]
for name in files:
    source=(prior/name).read_text('utf-8')
    source=source.replace('audit-20261206','audit-20261207')
    destination=out/name
    destination.parent.mkdir(parents=True,exist_ok=True)
    with destination.open('x',encoding='utf-8') as stream:stream.write(source)
    if name.endswith('.py'):compile(source,str(destination),'exec')
    else:subprocess.run(['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(destination)],check=True)
    records.append(dict(path=name,sha256=hashlib.sha256(destination.read_bytes()).hexdigest()))
Path(__file__).with_name('ui-script-pins.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
print(json.dumps(dict(status='PASS',scriptCount=len(records))))
