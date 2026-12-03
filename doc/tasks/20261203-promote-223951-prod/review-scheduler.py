import hashlib,json,sys
from pathlib import Path
out=Path('C:/SpugHandoff/release/private/promote-223951-20261203')
mode=sys.argv[1];assert mode in ('pause','restore')
raw=out/('scheduler-control-startupfix-prod-'+mode+'.private.json')
v=json.loads(raw.read_text(encoding='utf-8'))
assert v['releaseTag']=='2026-12-02-22-39-51' and v['environment']=='prod' and not v.get('error')
assert len(v['checks'])==4 and all(c['status']=='PASS' for c in v['checks'])
assert set(v['checks'][-1]['ids'])=={5624,5623,5621,5620,5610,5609,5601}
events=v['observations']
assert [e['kind'] for e in events]==['requestfailed','console','interception','requestfailed','console','http','console']
assert events[0]['path']=='https://hm.baidu.com/hm.js' and events[0]['error']=='net::ERR_CONNECTION_CLOSED'
assert events[2]['path']=='/admin-api/workbench/context' and events[2]['method']=='POST'
assert events[5]['path']=='/user/avatar/20251220/blob_1766215463801.jpg' and events[5]['status']==502
notes=['External analytics connection failure; authentication, full scheduler inventory and all seven exact actions passed.','Console companion of event0.','Predeclared boundary blocked nonrequired workbench POST; scheduler inventory and status mutations/readbacks all passed.','Requestfailure companion of event2; no scheduler request blocked.','Console companion of event2.','External avatar502; authenticated identity and usable scheduler controls separately verified; cosmetic resource only.','Console companion of event5.']
report=dict(environment='prod',releaseTag=v['releaseTag'],scope='Exact original seven scheduler '+mode+' actions only',status='PASS_WITH_OBSERVATIONS',reviewer='Codex',rawEvidence=str(raw),rawSha256=hashlib.sha256(raw.read_bytes()).hexdigest(),startedAt=v['startedAt'],endedAt=v['endedAt'],checks=v['checks'],observations=[dict(eventIndex=i,kind=e['kind'],assessment=notes[i],disposition='nonblocking') for i,e in enumerate(events)])
(out/('scheduler-prod-'+mode+'.review.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS_WITH_OBSERVATIONS: four checks, seven original scheduler actions, seven reviewed events.')
