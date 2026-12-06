"""Print only validation checks and redacted event diagnostics, never page data."""
import json,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release/private')
base=root/'latest-7e8ece9d-20261206'
env,mode=sys.argv[1:3]
assert env in ('test','prod') and mode in ('pause','restore','acceptance')
base=base/('prod' if env=='prod' else 'test-retry1')
if mode=='acceptance':
    path=base/('pages-test' if env=='test' else 'pages-prod-acceptance')/'menu-page.private.json'
else:path=base/f'scheduler-control-startupfix-{env}-{mode}.private.json'
data=json.loads(path.read_text('utf8'))
result={k:data.get(k) for k in ('status','releaseTag','environment','checks','error','observations')}
text=json.dumps(result,ensure_ascii=False,indent=2)
creds=json.loads((root/'loginCredentials.json').read_text('utf-8-sig'))
for k,v in creds.items():
    if isinstance(v,str) and ('password' in k.lower() or 'token' in k.lower()) and v:text=text.replace(v,'<redacted>')
print(text)
