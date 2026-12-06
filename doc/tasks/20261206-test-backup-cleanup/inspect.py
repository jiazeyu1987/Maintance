import json,sys,sqlite3,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release'); task=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
from post_release_cleanup import protected_tags
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
 state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
print(json.dumps(dict(active=[dict(id=j['id'],action=j['action'],status=j['status']) for j in state['jobs'] if j['status'] in ('running','queued')],protectedTags=sorted(protected_tags(state))),ensure_ascii=False))
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));p=r.profile('test');assert p['host']=='172.30.30.58'
o=r.observe('test');print(json.dumps({k:o.get(k) for k in ('releaseTag','backendHealth','frontendHttpStatus','maintenance','images')}))
code='base='+repr(p['stagingRoot'])+'\n'+'''
import json,os,shutil,subprocess
from pathlib import Path
base=Path(base)
rows=[]
for directory,dirs,files in os.walk(str(base),followlinks=False):
 for name in files:
  path=Path(directory)/name
  s=path.lstat()
  if s.st_size>100000000 or name=='recovery-record.private.json':
   row=dict(path=str(path),bytes=s.st_size,inode=s.st_ino,device=s.st_dev,nlink=s.st_nlink,mtimeNs=s.st_mtime_ns)
   if name=='recovery-record.private.json':
    v=json.loads(path.read_text('utf8'));row['record']={k:v.get(k) for k in ('releaseTag','manifestSha256','packageSha256','jobId','sha256','path')};row['resources']=[dict(path=x.get('artifact',{}).get('path'),sha256=x.get('artifact',{}).get('sha256')) for x in v.get('resources',[])]
   rows.append(row)
print(json.dumps(dict(base=str(base),disk=shutil.disk_usage(str(base))._asdict(),files=rows)))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=120)
assert v.returncode==0,'Remote inventory failed'
data=json.loads(v.stdout);(task/'inventory.json').write_text(json.dumps(data,indent=2),encoding='utf8')
print(json.dumps(data,ensure_ascii=False))
