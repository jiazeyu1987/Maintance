import json,sys,subprocess,sqlite3
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/latest-7e8ece9d-20261206'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
from post_release_cleanup import protected_tags
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
tags=['2026-12-04-22-47-37','2026-12-04-01-01-40','2026-11-29-03-06-11']
assert not set(tags)&protected_tags(state)
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));p=r.profile('test');assert p['host']=='172.30.30.58'
code='root='+repr(p['stagingRoot'])+'\ntags='+repr(tags)+'''
import json,os,hashlib
from pathlib import Path
rows=[]
for tag in tags:
 d=Path(root)/tag
 if not d.exists():continue
 rows.append(dict(tag=tag,path=str(d),entries=[dict(name=f.name,size=f.stat().st_size,directory=f.is_dir(),link=f.is_symlink()) for f in d.iterdir()]))
print(json.dumps(rows))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=60);assert v.returncode==0
rows=json.loads(v.stdout);(out/'space-files.private.json').write_text(json.dumps(rows,indent=2),encoding='utf8');print(json.dumps(rows))
