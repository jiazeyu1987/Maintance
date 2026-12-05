import sys,json,sqlite3,psutil
from pathlib import Path
root=Path('C:/SpugHandoff/release');jid=sys.argv[1]
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
 j=json.loads(db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(jid,)).fetchone()[0])
p=psutil.Process(68024);assert p.create_time()==1796215283.485823
v={k:j.get(k) for k in ('id','action','status','createdAt','finishedAt','currentStep','error','effectsStarted','technicalVerification')}
v['logs']=j.get('logs',[])[-3:]
v['remoteCalls']=j.get('remoteCalls',[])[-2:]
v['executorCpu']=sum(p.cpu_times()[:2]);v['children']=[]
for c in p.children(recursive=True):
 try:v['children'].append({'pid':c.pid,'name':c.name(),'cpu':sum(c.cpu_times()[:2]),'io':c.io_counters()._asdict()})
 except psutil.NoSuchProcess:pass
print(json.dumps(v,ensure_ascii=False))
