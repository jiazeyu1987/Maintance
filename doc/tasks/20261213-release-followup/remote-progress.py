import sys,json,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/latest-followup-1213'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
jobid=sys.argv[1]
j=json.loads((out/(jobid+'.private.json')).read_text('utf-8'))
op=json.loads((out/(jobid+'-remote.private.json')).read_text('utf-8'))
assert op['jobId']==jobid and op['status']=='running'
env=next(x['env'] for x in j['remoteOperations'] if x['operationId']==op['operationId'])
r=Runtime(json.loads((root/'executor.private.json').read_text('utf-8-sig')))
r.operation_context.binding=(j,lambda:None)
p=r.profile(env)
code='from pathlib import Path\nimport json,os,subprocess\n'
code+='containers='+repr({k:p[k] for k in ('backend','frontend')})+'\n'
code+='pid='+repr(op['pid'])+'\nexpected='+repr(op['processStart'])+'\n'
code+='root=Path('+repr(p['stagingRoot'])+')/'+repr(j['releaseTag'])+'\n'
code+='''
fields=Path('/proc/%d/stat'%pid).read_text().rsplit(')',1)[1].split()
assert fields[19]==expected
queue=[pid];processes=[]
while queue:
 n=queue.pop(0);d=Path('/proc/%d'%n)
 try:
  stat=(d/'stat').read_text().rsplit(')',1)[1].split()
  children=(d/('task/%d/children'%n)).read_text().split();queue.extend(int(c) for c in children)
  processes.append(dict(pid=n,name=(d/'comm').read_text().strip(),state=stat[0],cpuTicks=int(stat[11])+int(stat[12]),wait=(d/'wchan').read_text().strip()))
 except FileNotFoundError:pass
files=[dict(name=f.name,bytes=f.stat().st_size,mtime=f.stat().st_mtime) for f in root.iterdir() if f.is_file() and not f.name.endswith('.sql')]
states={}
for role,name in containers.items():
 c=json.loads(subprocess.check_output(['docker','inspect',name]))[0]
 states[role]={'running':c['State']['Running'],'health':c['State'].get('Health',{}).get('Status'),'image':c['Config']['Image']}
print(json.dumps(dict(processes=processes,files=files,containers=states)))
'''
run=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=45)
(out/(jobid+'-progress.stderr.private.log')).write_bytes(run.stderr)
assert run.returncode==0,'Bound read-only progress inspection failed'
v=json.loads(run.stdout)
(out/(jobid+'-progress.private.json')).write_text(json.dumps(v),encoding='utf-8')
print(json.dumps({'processes':v['processes'],'containers':v['containers'],'recoveryFiles':[f for f in v['files'] if f['name'].startswith(('recovery','data-','upgrade','deployment','runtime'))]}))
