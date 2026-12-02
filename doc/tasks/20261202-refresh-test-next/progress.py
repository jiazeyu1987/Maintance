import json, sqlite3, psutil, sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
out=root/'private/refresh-test-20261202'
attempt=sys.argv[1] if len(sys.argv)>1 else '1'
assert attempt in ('1','2')
submission=json.loads((out/('build-submission.json' if attempt=='1' else 'build-submission-2.json')).read_text(encoding='utf-8'))
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    row=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(submission['id'],)).fetchone()
    assert row,'Original build missing'
    job=json.loads(row[0])
value={k:job.get(k) for k in ('id','status','releaseTag','currentStep','buildWorktree','createdAt','finishedAt','error')}
value['executors']=[]
for p in psutil.process_iter(['pid','name','create_time']):
    try:
        if p.info['name'].lower().startswith('python') and any(x.endswith('executor.py') for x in p.cmdline()):
            value['executors'].append(dict(pid=p.pid,created=p.create_time(),cwd=p.cwd(),children=[dict(pid=c.pid,name=c.name(),status=c.status(),cpuSeconds=round(c.cpu_times().user,1),rssBytes=c.memory_info().rss) for c in p.children(recursive=True)]))
    except (psutil.NoSuchProcess,psutil.AccessDenied):
        continue
(out/('build-progress.json' if attempt=='1' else 'build-progress-2.json')).write_text(json.dumps(value,indent=2),encoding='utf-8')
print(json.dumps(value))
