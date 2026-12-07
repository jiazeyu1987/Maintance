import json
from pathlib import Path
import sys
from urllib.request import Request,build_opener,ProxyHandler

root=Path('C:/SpugHandoff/release');out=root/'private/validated-test-prod-20261207'
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
request=Request('http://127.0.0.1:'+str(config['port'])+'/state',headers={'X-Release-Key':config['bridgeKey']})
with build_opener(ProxyHandler({})).open(request,timeout=20) as response:state=json.load(response)
job=next(j for j in state['jobs'] if j['id']==sys.argv[1])
(out/('http-'+job['id']+'.private.json')).write_text(json.dumps(job,ensure_ascii=False),encoding='utf-8')
print(json.dumps({k:job.get(k) for k in ('id','status','currentStep','error','releaseTag','finishedAt')},ensure_ascii=False))
