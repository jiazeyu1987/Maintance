import json,sys,subprocess,sqlite3
from pathlib import Path
root=Path('C:/SpugHandoff/release')
out=root/'private/refresh-test-prod-20261204/repaired-7e48ceecbf0a'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text(encoding='utf-8')))
p=r.profile('test');assert p['host']=='172.30.30.58'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    job=json.loads(db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",('JOB-a511086a35',)).fetchone()[0])
staging=job.get('runtimeStagingRoots',{}).get('test',p['stagingRoot'])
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
print(json.dumps(dict(processes=found)))
'''
code+='\nfolder=Path('+repr(staging+'/2026-12-04-22-47-37')+')\nprint(json.dumps(dict(evidence=[dict(name=x.name,size=x.stat().st_size,mtime=x.stat().st_mtime) for x in folder.iterdir() if x.is_file() and (x.suffix==".json" or x.name.startswith("recovery") or x.suffix==".sql")])))\n'
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=40)
assert v.returncode==0,'Readonly process observation failed'
j=[json.loads(line) for line in v.stdout.splitlines()];(out/'remote-process.json').write_text(json.dumps(j,indent=2),encoding='utf-8');print(json.dumps(j))
