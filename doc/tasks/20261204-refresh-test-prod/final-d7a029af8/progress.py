import json, sqlite3, psutil, sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
out=root/'private/refresh-test-prod-20261204/final-d7a029af8'
name=sys.argv[1] if len(sys.argv)>1 else 'build'
assert name in ('build','resume-sealed','check-prerequisites','publish-test','preflight','promote','accept')
if name in ('preflight','promote','accept'):
    out=out/'prod'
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
value['technicalStatus']=(job.get('technicalVerification') or {}).get('status')
value['children']=[]
for p in executor.children(recursive=True):
    try:
        value['children'].append(dict(pid=p.pid,name=p.name(),cpuSeconds=round(p.cpu_times().user,1),rssBytes=p.memory_info().rss,io=p.io_counters()._asdict()))
    except psutil.NoSuchProcess:
        pass
(out/(name+'-progress.json')).write_text(json.dumps(value,indent=2),encoding='utf-8')
if name=='build':
    value['ownedOrphanCleanup']=[]
    for proc in psutil.process_iter(['pid','name','cmdline']):
        args=proc.info.get('cmdline') or []
        if proc.info.get('name','').lower()=='git.exe' and 'remove' in args and any('build/2026-12-05-02-19-52' in a.replace('\\','/') for a in args):
            try:value['ownedOrphanCleanup'].append(dict(pid=proc.pid,cpuSeconds=proc.cpu_times().user,io=proc.io_counters()._asdict()))
            except psutil.NoSuchProcess:pass
print(json.dumps({k:value.get(k) for k in ('id','status','releaseTag','currentStep','finishedAt','error','technicalStatus','recentLogs','ownedOrphanCleanup')},ensure_ascii=False))
