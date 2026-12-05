import json, sqlite3, psutil, sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
out=root/'private/refresh-test-prod-20261204/repaired-7e48ceecbf0a'
name=sys.argv[1] if len(sys.argv)>1 else 'build'
assert name in ('build','resume-sealed','check-prerequisites','publish-test')
submission=json.loads((out/(name+'-submission.json')).read_text(encoding='utf-8'))
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    row=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(submission['id'],)).fetchone()
    assert row,'Original build missing'
    job=json.loads(row[0])
value={k:job.get(k) for k in ('id','status','releaseTag','currentStep','buildWorktree','createdAt','finishedAt','error')}
value['recentLogs']=job.get('logs',[])[-5:]
executor=psutil.Process(68024)
assert executor.create_time()==1796215283.485823
value['executorActivity']=dict(cpuSeconds=round(sum(executor.cpu_times()[:2]),1),io=executor.io_counters()._asdict())
value['buildWorktreeCleanup']=job.get('buildWorktreeCleanup')
value['children']=[]
for p in executor.children(recursive=True):
    try:
        value['children'].append(dict(pid=p.pid,name=p.name(),cpuSeconds=round(p.cpu_times().user,1),rssBytes=p.memory_info().rss,io=p.io_counters()._asdict()))
    except psutil.NoSuchProcess:
        pass
(out/(name+'-progress.json')).write_text(json.dumps(value,indent=2),encoding='utf-8')
print(json.dumps(value))
