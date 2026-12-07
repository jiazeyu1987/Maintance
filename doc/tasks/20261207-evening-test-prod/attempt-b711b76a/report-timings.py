import json
from pathlib import Path
import sys
from datetime import datetime,timedelta,timezone

root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
state=read_state(root/'state/state.sqlite3')
zone=timezone(timedelta(hours=8))
def stamp(text):return datetime.strptime(text,'%Y-%m-%d-%H-%M-%S').replace(tzinfo=zone)
reports=[]
for job in state['jobs']:
    if not str(job.get('requestId','')).startswith('validated-1207-'):continue
    steps=[dict(step=line['message'][6:],time=line['time']) for line in job.get('logs',[]) if line.get('message','').startswith('Step: ')]
    for index,step in enumerate(steps):
        end=steps[index+1]['time'] if index+1<len(steps) else job.get('finishedAt')
        if end:step['elapsedSeconds']=(stamp(end)-stamp(step['time'])).total_seconds()
    row={key:job.get(key) for key in ('id','action','status','releaseTag','createdAt','finishedAt')}
    row['steps']=steps
    if job.get('buildTimings'):row['buildTimings']=job['buildTimings']
    if row['createdAt'] and row['finishedAt']:row['elapsedSeconds']=(stamp(row['finishedAt'])-stamp(row['createdAt'])).total_seconds()
    reports.append(row)
result=dict(status='observed',jobs=reports,localValidation=dict(frontendTests=482,backendTests=911,backendReactorSeconds=509,frontendDependencyInstallSeconds=219.4),note='Local validation ran concurrently. Do not sum overlapping durations. Checkpoint/upload times are only claimed where actual job steps distinguish them.')
(task/'release-timings.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({key:result[key] for key in ('status','localValidation')}))
