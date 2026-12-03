import hashlib,json
from pathlib import Path
out=Path('C:/SpugHandoff/release/private/promote-223951-20261203')
raw=out/'pages-prod-baseline/login-baseline.private.json'
v=json.loads(raw.read_text(encoding='utf-8'))
assert not v.get('error') and v['checks']==[dict(name='real-login',status='PASS')]
events=v['observations']
assert len(events)==5 and [e['kind'] for e in events]==['requestfailed','console','interception','requestfailed','console']
assert events[0]['path']=='https://hm.baidu.com/hm.js' and events[0]['error']=='net::ERR_CONNECTION_CLOSED'
assert events[2]['path']=='/admin-api/workbench/context' and events[2]['method']=='POST'
notes=['Nonessential external analytics connection closed; actual authentication and shell passed.','Console companion of event0.','Predeclared readonly boundary blocked workbench POST; workbench explicitly excluded from baseline authentication. Screenshot loading pane retained, not claimed functional.','Request-failure companion of event2.','Console companion of event2.']
report=dict(status='PASS_WITH_OBSERVATIONS',scope='Predeployment authentication only; not new-version or workbench acceptance',environment='prod',releaseTag=v['releaseTag'],rawSha256=hashlib.sha256(raw.read_bytes()).hexdigest(),checks=v['checks'],startedAt=v['startedAt'],endedAt=v['endedAt'],reviewer='Codex',observations=[dict(eventIndex=i,kind=e['kind'],assessment=notes[i],disposition='nonblocking') for i,e in enumerate(events)])
(out/'baseline-review.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS_WITH_OBSERVATIONS: authentication, 5 independently reviewed observations.')
