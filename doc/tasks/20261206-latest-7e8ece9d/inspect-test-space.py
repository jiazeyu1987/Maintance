import json,sys,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/latest-7e8ece9d-20261206'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')))
p=r.profile('test');assert p['host']=='172.30.30.58'
job=json.loads((out/'job-JOB-fc02653259.json').read_text('utf8'))
r.operation_context.binding=(job,lambda:None)
p=r.profile('test')
code='''import json,subprocess,os,shutil
from pathlib import Path
results={}
for name,args in [('df',['df','-B1',STAGING]),('staging',['du','-x','-B1','--max-depth=2',STAGING]),('parent',['du','-x','-B1','--max-depth=1',str(Path(STAGING).parent)]),('mount',['findmnt','-T',STAGING])]:
 c=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,universal_newlines=True,timeout=90);results[name]=dict(exitCode=c.returncode,output=c.stdout)
print(json.dumps(results))
'''
code='STAGING='+repr(p['stagingRoot'])+'\n'+code
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=240)
(out/'test-space-read-stderr.log').write_bytes(v.stderr)
assert v.returncode==0,'Read-only remote space audit failed'
data=json.loads(v.stdout);(out/'test-space-audit.private.json').write_text(json.dumps(data,indent=2),encoding='utf8')
print(json.dumps(data))
