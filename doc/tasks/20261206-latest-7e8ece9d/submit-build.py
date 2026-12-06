import json,sqlite3,subprocess,sys,psutil
from pathlib import Path
from types import SimpleNamespace
from urllib.request import Request,urlopen
root=Path('C:/SpugHandoff/release');task=Path(__file__).parent;out=root/'private/latest-7e8ece9d-20261206'
c=json.loads((root/'executor.private.json').read_text('utf8'))
v=json.loads((task/'final-validation.json').read_text('utf8'));assert v['status']=='PASS';commit=v['commit']
pre=json.loads((task/'candidate-preflight.json').read_text('utf8'));assert pre['status']=='PASS' and pre['commit']==commit
for repo in (c['repo'],str(root/'app-latest-7e8ece9d')):
 assert subprocess.check_output(['git','-C',repo,'rev-parse','HEAD']).decode().strip()==commit
assert not subprocess.check_output(['git','-C',str(root/'app-latest-7e8ece9d'),'status','--porcelain']).strip()
request_id='latest-7e8ece9d-20261206-build-'+commit[:12]
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
 rows=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.status') IN ('running','queued','interrupted') OR json_extract(j.value,'$.requestId')=?",(request_id,))
 jobs=[json.loads(x[0]) for x in rows]
assert not [j for j in jobs if j['status']!='interrupted' or not j.get('resolution')]
p=psutil.Process(68024);assert p.create_time()==1796215283.485823
sys.path[:0]=[str(root/'mt-latest-7e8ece9d'),str(root/'mt-latest-7e8ece9d/ops/spug/release-center')]
from intruoyi_build import check_local_space
storage=check_local_space(SimpleNamespace(c=c,root=root/'state'))
payload=dict(applicationId='intruoyi',commit=commit,requestId=request_id)
with (out/'build-intent.json').open('x',encoding='utf8') as f:json.dump(dict(payload=payload,storage=storage),f)
req=Request('http://127.0.0.1:'+str(c['port'])+'/actions/build-release',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Release-Key':c['bridgeKey'],'X-Release-Actor':'codex-latest-7e8ece9d-20261206'})
with urlopen(req,timeout=60) as response:result=json.load(response)
(out/'build-submission.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps({k:result.get(k) for k in ('id','action','status','releaseTag')}))
