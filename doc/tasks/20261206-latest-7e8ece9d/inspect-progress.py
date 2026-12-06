import json,sqlite3,psutil
from pathlib import Path
with sqlite3.connect('file:C:/SpugHandoff/release/state/state.sqlite3?mode=ro',uri=True) as db:
    rows=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.status') IN ('running','queued')")
    jobs=[json.loads(r[0]) for r in rows]
print(json.dumps(dict(activeJobs=[{k:j.get(k) for k in ('id','action','status','releaseTag')} for j in jobs])))
for p in psutil.process_iter(['name','cmdline']):
    if p.info['name']=='python.exe' and any(a.endswith('prepare-workspaces.py') for a in p.info['cmdline'] or []):
        print(json.dumps(dict(pid=p.pid,created=p.create_time(),children=[dict(pid=c.pid,name=c.name(),created=c.create_time()) for c in p.children(recursive=True)])))
folder=Path('C:/SpugHandoff/release/private/latest-7e8ece9d-20261206')
for f in folder.glob('*create.log'):
    print(f.name,f.stat().st_size)
