import json,sys,subprocess,difflib
from pathlib import Path
root=Path('C:/SpugHandoff/release');src=root/'source/ops/spug/release-center';out=root/'private/final-test-prod-20261208/prod'
sys.path.insert(0,str(src))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text('utf-8-sig')))
module=(src/'intruoyi_remote.py').read_text('utf-8').split("if __name__ == '__main__':")[0]
values={}
for env in ('prod','test'):
 p=r.profile(env)
 assert p['host']=={'prod':'172.30.30.57','test':'172.30.30.58'}[env]
 code=module+'\np='+repr(p)+'\nv=observe(p)\nprint(json.dumps({k:v[k] for k in ("schema","schemaSha256","databaseIdentity")}))\n'
 process=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=120)
 assert process.returncode==0,'Readonly metadata capture failed: '+env
 values[env]=json.loads(process.stdout)
 (out/(env+'-raw-schema.private.json')).write_text(json.dumps(values[env],indent=2),encoding='utf-8')
 print(json.dumps({'env':env,'schemaSha256':values[env]['schemaSha256']}),flush=True)
assert values['test']['schemaSha256']=='7ab89a238ee0c8b4cd29303bba76f94c68c72201dc34cee6d16ce1adaa4c3da4','Comparison is not the registered schema'
report={}
for k,a in values['test']['schema'].items():
 b=values['prod']['schema'][k]
 if a!=b:
  report[k]=list(difflib.unified_diff(a if isinstance(a,list) else a.splitlines(),b if isinstance(b,list) else b.splitlines(),fromfile='registered-schema-equivalent-test',tofile='actual-prod',lineterm=''))
(out/'schema-diff.private.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
