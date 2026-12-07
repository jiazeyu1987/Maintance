import hashlib
import json
from pathlib import Path
import subprocess

root=Path('C:/SpugHandoff/release/private/latest-test-prod-20261207')
records=[]
for folder in (root,root/'prod'):
    path=folder/'scheduler-control.cjs'
    backup=path.with_suffix('.initial.cjs')
    raw=(backup if backup.exists() else path).read_bytes();source=raw.decode('utf-8').replace('\r\n','\n')
    old="  const firstBody=await(await firstJobs).json();"
    assert old in source
    declaration=" const firstJobs=page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/infra/job/page'));"
    assert declaration in source
    # Response listener already records all actual list responses. Create the
    # awaited promise only immediately before the UI action that navigates.
    source=source.replace(declaration,' let firstJobs;')
    anchor="  await page.getByRole('button',{name:'登录',exact:true}).click();"
    assert anchor in source
    source=source.replace(anchor,"  firstJobs=page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/infra/job/page')).then(response=>({response}),error=>({error}));\n"+anchor)
    source=source.replace(old,"  const firstResult=await firstJobs;if(firstResult.error)throw firstResult.error;const firstBody=await firstResult.response.json();")
    if not backup.exists():
        with backup.open('xb') as stream:stream.write(raw)
    path.write_bytes(source.encode('utf-8'))
    assert path.read_text('utf-8')==source
    subprocess.run(['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(path)],check=True)
    records.append(dict(path=str(path),before=hashlib.sha256(raw).hexdigest(),after=hashlib.sha256(path.read_bytes()).hexdigest()))
Path(__file__).with_name('scheduler-wait-fix.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
print('scheduler timing corrected; original preserved')
