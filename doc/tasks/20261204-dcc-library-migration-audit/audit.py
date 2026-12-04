import concurrent.futures,json,subprocess,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');src=root/'source/ops/spug/release-center'
sys.path.insert(0,str(src))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text(encoding='utf-8')))
ids=['20261104_dcc_independent_libraries','20261105_dcc_library_role_permissions']
module=(src/'intruoyi_remote.py').read_text(encoding='utf-8').split("if __name__ == '__main__':")[0]
def audit(env):
 p=r.profile(env);assert p['host']=={'test':'172.30.30.58','prod':'172.30.30.57'}[env]
 code=module+'\np='+repr(p)+'\nids='+repr(ids)+'''
tables=[x for x in sql(p,'SHOW TABLES;').splitlines() if re.search(r'release.*migration|migration.*history|databasechangelog|flyway',x,re.I)]
result={}
for table in tables:
 assert re.fullmatch(r'[A-Za-z0-9_]+',table)
 definition=sql(p,'DESCRIBE `'+table+'`;')
 columns=[line.split('\\t')[0] for line in definition.splitlines()]
 rows=sql(p,'SELECT * FROM `'+table+'`;').splitlines()
 matches=[dict(zip(columns,row.split('\\t'))) for row in rows if any(i in row for i in ids)]
 result[table]=dict(columns=columns,matches=matches)
print(json.dumps(result))
'''
 v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=60)
 assert v.returncode==0,env+' readonly query failed'
 return env,json.loads(v.stdout)
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:results=dict(pool.map(audit,['test','prod']))
m=json.loads((root/'state/packages/2026-12-04-10-07-17/manifest.json').read_text(encoding='utf-8'))
def matches(value):
 if isinstance(value,dict):
  if any(any(i in str(v) for i in ids) for v in value.values() if isinstance(v,str)):yield value
  else:
   for v in value.values():yield from matches(v)
 elif isinstance(value,list):
  for v in value:yield from matches(v)
results['manifest']=list(matches(m))
Path(__file__).with_name('result.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(results,ensure_ascii=False))
