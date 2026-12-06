import json,sys,subprocess,sqlite3
from pathlib import Path
root=Path('C:/SpugHandoff/release')
out=root/'private/latest-7e8ece9d-20261206'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text(encoding='utf-8')))
env=sys.argv[1] if len(sys.argv)>1 else 'test';assert env in ('test','prod')
out=out/('prod' if env=='prod' else 'test-retry1')
submission=json.loads((out/('publish-test-submission.json' if env=='test' else 'promote-submission.json')).read_text('utf8'))
p=r.profile(env);assert p['host']=={'test':'172.30.30.58','prod':'172.30.30.57'}[env]
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    job=json.loads(db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(submission['id'],)).fetchone()[0])
r.operation_context.binding=(job,lambda:None)
staging=r.profile(env)['stagingRoot']
receipt=json.loads((out/'remote-deploy-observation.json').read_text(encoding='utf-8'))
pid=int(receipt['pid'])
code='import subprocess,json\nfrom pathlib import Path\nrootpid='+str(pid)+'''
rows=subprocess.check_output(['ps','-eo','pid,ppid,comm,etime,time,stat'],universal_newlines=True).splitlines()[1:]
selected={rootpid};found=[]
for _ in range(8):
 for line in rows:
  parts=line.split()
  if int(parts[0]) in selected or int(parts[1]) in selected:
   selected.add(int(parts[0]))
   if line not in found:found.append(line)
actions=[]
for process_id in selected:
 try:
  args=Path('/proc/'+str(process_id)+'/cmdline').read_bytes().split(bytes([0]))
 except FileNotFoundError:
  continue
 if args and Path(args[0].decode()).name=='docker' and len(args)>1:
  classification='other'
  for marker,label in [(b'CHECKSUM TABLE ', 'table-checksum'),(b'DESCRIBE ', 'table-describe')]:
   if any(marker in arg for arg in args):classification=label
  actions.append(dict(pid=process_id,action=args[1].decode(),classification=classification))
print(json.dumps(dict(processes=found,actions=actions)))
'''
code+='\nfolder=Path('+repr(staging+'/2026-12-06-19-39-58')+')\nprint(json.dumps(dict(evidence=[dict(name=x.name,size=x.stat().st_size,mtime=x.stat().st_mtime) for x in folder.iterdir() if x.is_file() and (x.suffix==".json" or x.name.startswith("recovery") or x.suffix==".sql")])))\n'
code+='\nprogress=json.loads((folder/"deployment-progress.private.json").read_text())\nprint(json.dumps(dict(deploymentProgress=progress)))\n'
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=40)
assert v.returncode==0,'Readonly process observation failed'
j=[json.loads(line) for line in v.stdout.splitlines()];(out/'remote-process.json').write_text(json.dumps(j,indent=2),encoding='utf-8')
print(json.dumps(dict(processes=j[0]['processes'],actions=j[0]['actions'],evidence=[x for x in j[1]['evidence'] if x['name'].startswith('recovery') or x['name'].startswith('database-contract-after')],progress=j[2]['deploymentProgress'])))
