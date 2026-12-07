import json,sys,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));p=r.profile('test');assert p['host']=='172.30.30.58'
code='''import json,subprocess,concurrent.futures
def run(args):
 try:
  p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=45)
  return dict(command=args,exitCode=p.returncode,stdout=p.stdout.decode('utf8',errors='replace'),stderr=p.stderr.decode('utf8',errors='replace')[:500])
 except subprocess.TimeoutExpired as e:return dict(command=args,status='TIMEOUT',stdout=(e.output or b'').decode('utf8',errors='replace'))
cmds=[['du','-x','-B1','--max-depth=2','/var/lib/docker/intruoyi-data/backup-restore-lab'],['du','-x','-B1','--max-depth=2','/var/lib/docker/intruoyi-data/spug-main-restore-20261104-v3'],['findmnt','--json','-o','TARGET,SOURCE,FSTYPE']]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:rows=list(ex.map(run,cmds))
print(json.dumps(rows))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=100);assert v.returncode==0
d=json.loads(v.stdout);(task/'large-directories.json').write_text(json.dumps(d,indent=2),encoding='utf8')
for row in d:
 if row['command'][0]=='du':print(row['command'],row.get('status',row.get('exitCode')),row['stdout'])
