import json,sys,sqlite3,subprocess,psutil
from pathlib import Path
from urllib.request import Request,urlopen
root=Path('C:/SpugHandoff/release');out=root/'private/refresh-test-prod-20261204/repaired-7e48ceecbf0a'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
config=json.loads((root/'executor.private.json').read_text('utf8'));r=Runtime(config);p=r.profile('test')
assert p['host']=='172.30.30.58' and psutil.Process(68024).create_time()==1796215283.485823
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
 jobs=[json.loads(x[0]) for x in db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j")]
j=next(j for j in jobs if j['id']=='JOB-a511086a35')
assert j['status']=='failed' and not j.get('resolution') and not j.get('effectsStarted')
assert not any(j['status'] in ('running','queued') for j in jobs)
observation=r.observe('test')
assert observation['fingerprint']==j['originFingerprint']
assert observation['backendHealth']['status']=='UP' and observation['frontendHttpStatus']==200
code='''import json,subprocess
from pathlib import Path
v=json.loads(Path('/var/lib/docker/intruoyi-releases/2026-12-05-01-02-02-word-http/main-release-origin-restoration-v2.json').read_text('utf8'))
assert v['status']=='failed' and v['errorType']=='URLError'
assert [s['step'] for s in v['steps']]==['stop-temporary-intent','temporary-stopped','temporary-retained','origin-name-restored','origin-started','failed-no-automatic-replay']
a=json.loads(subprocess.check_output(['docker','inspect','intruoyi-july-unified-58-frontend']))[0]
b=json.loads(subprocess.check_output(['docker','inspect','intruoyi-word-retained-2026-12-05-01-02-02']))[0]
assert a['Id']==v['oldId'] and a['State']['Running']
assert b['Id']==v['temporaryId'] and not b['State']['Running']
print(json.dumps({'originalReceipt':v,'originalContainerId':a['Id'],'temporaryContainerRetained':b['Id']}))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=30)
assert v.returncode==0,'Read-only restoration evidence failed'
evidence=json.loads(v.stdout)
evidence['observation']=observation
evidence['conclusion']='Exact original containers and full fingerprint restored; localhost probe failed because original frontend is bound to configured server ingress. Configured public ingress verified HTTP200 by formal Runtime.observe. No further container actions.'
(out/'restored-origin-final-verification.private.json').write_text(json.dumps(evidence,indent=2),encoding='utf8')
print(json.dumps({'restoredFingerprint':observation['fingerprint'],'backendHealth':observation['backendHealth'],'frontendHttpStatus':observation['frontendHttpStatus']}))
if len(sys.argv)>1 and sys.argv[1]=='close':
 payload=dict(applicationId='intruoyi',releaseTag=j['releaseTag'],jobId=j['id'],decision='abandon',requestId='refresh-224737-close-drift-after-retained-origin',note='User confirmed temporary other-machine frontend and explicitly selected current int_main only. Retained exact original frontend restored; formal observation equals original full fingerprint. Preserve failed pre-effect attempt and all temporary-release evidence; no SQL replay or release acceptance implied.')
 with (out/'close-drift-intent.json').open('x',encoding='utf8') as f:json.dump(payload,f)
 request=Request('http://127.0.0.1:'+str(config['port'])+'/actions/resolve-task',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Release-Key':config['bridgeKey'],'X-Release-Actor':'codex-test-refresh-7e48ceecbf0a'})
 with urlopen(request,timeout=60) as response:value=json.load(response)
 (out/'close-drift-submission.json').write_text(json.dumps(value,indent=2),encoding='utf8')
 print(json.dumps({k:value.get(k) for k in ('id','action','status','releaseTag')}))
