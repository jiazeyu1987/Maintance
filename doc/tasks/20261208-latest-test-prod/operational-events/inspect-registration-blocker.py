import json,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
s=read_state(root/'state/state.sqlite3')
for j in s['jobs']:
    relevant=(j.get('requestId')=='final-1208-prod-register-approved-event' or j['status'] in ('running','interrupted') or
      (j.get('effectsStarted') and j['status']=='failed' and not j.get('resolution') and (j.get('target') not in ('test','prod','backup') or j['target']=='prod' or any(x.get('env')=='prod' for x in j.get('remoteOperations',[])))))
    if relevant:print(json.dumps({k:j.get(k) for k in ('id','requestId','action','target','status','currentStep','effectsStarted','resolution','error')},ensure_ascii=False))
print(json.dumps({k:s['environments']['prod'].get(k) for k in ('maintenance','maintenanceUnknown','recoveryPending','releaseTag')}))
