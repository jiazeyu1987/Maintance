import json,subprocess
from pathlib import Path
task=Path(__file__).parent;prior=task.parent/'repaired-7e48ceecbf0a'
commit='20fa2d04b75a66c4a6343313032a1438552a13d2'
repo=Path('C:/Users/D01021/Documents/ChatGPT/IntRuoyi')
changes=subprocess.check_output(['git','-C',str(repo),'diff','--name-only','7e48ceecbf0aa7b1c13f3e30b9250dea607a10f8',commit],text=True,encoding='utf8').splitlines()
files=set(json.loads((prior/'frontend-validation-files.json').read_text('utf8')))
for p in changes:
 if p.startswith('IntRuoyiFronted/') and '/tests/' in p and p.endswith(('.cjs','.mjs')):files.add(p.removeprefix('IntRuoyiFronted/'))
(task/'frontend-validation-files.json').write_text(json.dumps(sorted(files),indent=2),encoding='utf8')
for name in ('verify-frontend.py','preflight-candidate.py','check-test-target.py','submit-build.py','progress.py'):
 content=(prior/name).read_text('utf8').replace('app-refresh-1204','app-refresh-1205').replace('mt-refresh-1204','mt-refresh-1205')
 content=content.replace('private/refresh-test-prod-20261204/repaired-7e48ceecbf0a','private/refresh-test-prod-20261204/latest-20fa2d04b')
 content=content.replace('7e48ceecbf0aa7b1c13f3e30b9250dea607a10f8',commit)
 with (task/name).open('x',encoding='utf8') as f:f.write(content)
content=(prior/'bind-migration-evidence.py').read_text('utf8').replace('app-refresh-1204','app-refresh-1205').replace("new='7e48ceecbf0aa7b1c13f3e30b9250dea607a10f8'","new='"+commit+"'")
content=content.replace('Repair changes only frontend tests and documentation; migration and its standalone executable test bytes are unchanged.','Latest candidate changes application behavior; migration and its standalone executable test bytes are independently unchanged. Reuses only original executed migration test, not application acceptance.')
with (task/'bind-migration-evidence.py').open('x',encoding='utf8') as f:f.write(content)
print(json.dumps({'commit':commit,'frontendTestFiles':len(files),'changedBackendTests':[p for p in changes if '/src/test/' in p]}))
