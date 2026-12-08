"""Observe current executor snapshot without loading the whole historical database."""
import json,sys
from pathlib import Path
from urllib.request import Request,build_opener,ProxyHandler
root=Path('C:/SpugHandoff/release');c=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
request=Request('http://127.0.0.1:'+str(c['port'])+'/state',headers={'X-Release-Key':c['bridgeKey']})
state=json.load(build_opener(ProxyHandler({})).open(request,timeout=45))
job=next(j for j in state['jobs'] if j['id']==sys.argv[1])
report={k:job.get(k) for k in ('id','status','action','currentStep','releaseTag','error','finishedAt')}
report['latestLogs']=job.get('logs',[])[-2:];report['timings']=job.get('buildTimings',[])[-2:]
report['cleanup']=job.get('buildWorktreeCleanup',{})
print(json.dumps(report,ensure_ascii=False))
