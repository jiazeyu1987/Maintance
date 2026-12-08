import json,sys,hashlib
from pathlib import Path
from urllib.request import Request,build_opener,ProxyHandler
root=Path('C:/SpugHandoff/release');out=root/'private/final-test-prod-20261208/prod'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime
c=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
state=json.load(build_opener(ProxyHandler({})).open(Request('http://127.0.0.1:'+str(c['port'])+'/state',headers={'X-Release-Key':c['bridgeKey']}),timeout=45))
registered=state['environments']['prod']
current=Runtime(c).observe('prod')
(out/'schema-drift-current.private.json').write_text(json.dumps(current,indent=2),encoding='utf-8')
(out/'schema-drift-registered.private.json').write_text(json.dumps(registered,indent=2),encoding='utf-8')
initial=json.loads((out.parent/'prod-baseline.private.json').read_text('utf-8'))
keys=('releaseTag','schemaSha256','ledgerSha256','fingerprint','observedAt','images','runtimeConfigSha256')
for name,v in [('registered',registered),('initial',initial),('current',current)]:
 print(json.dumps({'name':name,'keys':list(v),'identity':{k:v.get(k) for k in keys}},ensure_ascii=False))
for p in out.glob('scheduler-control-*-restore.private.json'):
 v=json.loads(p.read_text('utf-8'));print(json.dumps({'file':p.name,'status':v.get('status'),'checks':v.get('checks'),'observations':v.get('observations')},ensure_ascii=False))
