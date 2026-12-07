import json,sys,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));p=r.profile('test');assert p['host']=='172.30.30.58'
code='''import json,subprocess,concurrent.futures
from pathlib import Path
def run(args):
 try:
  p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=40)
  return dict(command=args,exitCode=p.returncode,stdout=p.stdout.decode('utf8',errors='replace'),stderr=p.stderr.decode('utf8',errors='replace')[:500])
 except subprocess.TimeoutExpired as e:return dict(command=args,status='TIMEOUT',stdout=(e.output or b'').decode('utf8',errors='replace'))
dirs=['release-lab-failed-first-install-rw-f97913e4151e','release-lab-failed-image-rw-3edade428025','intruoyi-releases','intruoyi-migration-rehearsal','intruoyi-test-next','intruoyi-release-center-runtime-verification-20261021','release-lab','intruoyi-data']
cmds=[['docker','system','df']]+[['du','-x','-B1','--max-depth=1','/var/lib/docker/'+x] for x in dirs if Path('/var/lib/docker',x).is_dir()]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:rows=list(ex.map(run,cmds))
print(json.dumps(rows))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=170)
assert v.returncode==0
d=json.loads(v.stdout);(task/'detail.json').write_text(json.dumps(d,indent=2),encoding='utf8')
for row in d:print(row['command'],row.get('status',row.get('exitCode')),row.get('stdout','')[-3000:])
