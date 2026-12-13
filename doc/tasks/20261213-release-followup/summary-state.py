import json,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
s=read_state(root/'state/state.sqlite3')
print(json.dumps({'activeJobs':[{k:j.get(k) for k in ('id','action','status','releaseTag')} for j in s['jobs'] if j['status'] in ('running','queued','interrupted')]}))
if len(sys.argv)>1:
 p=next(p for p in s['packages'] if p['releaseTag']==sys.argv[1])
 print(json.dumps({k:p.get(k) for k in ('releaseTag','stage','packageSha256','manifestSha256','sourceCommit','sourceBranch')},ensure_ascii=False))
 print(json.dumps({'outcomes':{env:{kind:{k:v.get(k) for k in ('status','jobId','time','operationId')} for kind,v in results.items() if isinstance(v,dict)} for env,results in p.get('outcomes',{}).items()}},ensure_ascii=False))
