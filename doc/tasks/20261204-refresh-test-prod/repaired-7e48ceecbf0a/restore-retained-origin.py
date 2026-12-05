"""Task-scoped operational undo of the explicitly superseded temporary frontend.

Retains both containers and an exclusive durable action receipt. Never replay.
"""
import json, sys, subprocess, sqlite3
from pathlib import Path
from datetime import datetime, timezone
root=Path('C:/SpugHandoff/release')
out=root/'private/refresh-test-prod-20261204/repaired-7e48ceecbf0a'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime, ssh_source_bytes
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')))
p=r.profile('test')
assert p['host']=='172.30.30.58'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
 jobs=[json.loads(x[0]) for x in db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE s.id=1")]
assert not any(j['status'] in ('running','queued') for j in jobs)
j=next(j for j in jobs if j['id']=='JOB-a511086a35')
assert j['status']=='failed' and not j.get('effectsStarted') and not j.get('resolution')
drain=json.loads((out/'drain-test-history.private.jsonl').read_text('utf8').splitlines()[-1])
assert drain['fired']==drain['transactions']==drain['enabled']=='0' and not drain['runs'].strip()
assert 0 <= (datetime.now(timezone.utc)-datetime.fromisoformat(drain['observedAt'])).total_seconds()<120
code='import json,subprocess,fcntl,os,time\nfrom pathlib import Path\nfrom datetime import datetime,timezone\nfrom urllib.request import urlopen\np='+repr(p)+'''
live=p['frontend']; old='intruoyi-word-previous-2026-12-05-01-02-02'
retained='intruoyi-word-retained-2026-12-05-01-02-02'
old_id='fc01680a4327f393be78605aabcc2e60dcdf6bf8b6d38f4b9db9c5035e8891b9'
new_id='a9df52cd723d673f0db6b81f72e9f13c5a98d265fa0cb8a09dc1169671903fa2'
previous=Path('/var/lib/docker/intruoyi-releases/2026-12-05-01-02-02-word-http/main-release-origin-restoration.json')
receipt=previous.with_name('main-release-origin-restoration-v2.json')
def inspect(name):return json.loads(subprocess.check_output(['docker','inspect',name]))[0]
def run(args):subprocess.run(['docker',*args],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=40)
def save(step):
 data['steps'].append({'step':step,'at':datetime.now(timezone.utc).isoformat()})
 temp=receipt.with_suffix('.new')
 with temp.open('w',encoding='utf8') as f:
  os.chmod(temp,0o600);json.dump(data,f);f.flush();os.fsync(f.fileno())
 os.replace(temp,receipt)
common=Path(p.get('operationLockRoot',p['stagingRoot']))
with (common/'runtime-operation.lock').open('r+') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert not receipt.exists(),'Original restoration already attempted; inspect receipt'
 prior=json.loads(previous.read_text('utf8'))
 assert prior['status']=='failed' and prior['errorType']=='TypeError'
 assert [step['step'] for step in prior['steps']]==['stop-temporary-intent','failed-no-automatic-replay']
 assert not Path('/etc/intruoyi-service-recovery/test.json').exists()
 assert subprocess.call(['pgrep','-f','[s]ervice_recovery'],stdout=subprocess.DEVNULL)==1
 a,b=inspect(live),inspect(old)
 assert a['Id']==new_id and a['State']['Running'] and a['Image']=='sha256:5c5225e451c887a0c96a2a3f184a0159a72d8a7125fc12a3426866a098e546b4'
 assert b['Id']==old_id and not b['State']['Running'] and b['Image']=='sha256:5d6e3e7a72c0cc317a71cce7e47e9de47f25010f6462fd20fd959b1f31d34cd5'
 names=subprocess.check_output(['docker','ps','-a','--format','{{.Names}}'],universal_newlines=True).splitlines()
 assert retained not in names
 data={'task':'20261204-refresh-test-prod','originalFailedJob':'JOB-a511086a35','previousAttempt':str(previous),'previousAttemptProof':'Python 3.6 rejected capture_output before subprocess launch; exact original containers unchanged','decision':'user requested current int_main only','oldId':old_id,'temporaryId':new_id,'steps':[],'status':'running'}
 with receipt.open('x',encoding='utf8') as f:
  os.chmod(receipt,0o600);json.dump(data,f);f.flush();os.fsync(f.fileno())
 try:
  save('stop-temporary-intent');run(['stop','--time','15',new_id]);save('temporary-stopped')
  run(['rename',new_id,retained]);save('temporary-retained')
  run(['rename',old_id,live]);save('origin-name-restored')
  run(['start',old_id]);save('origin-started')
  assert inspect(live)['Id']==old_id and inspect(live)['State']['Running']
  info=None
  for attempt in range(15):
   try:
    with urlopen('http://127.0.0.1:8081/release-info.json',timeout=3) as response:
     assert response.status==200
     info=json.load(response)
    break
   except OSError:
    if attempt==14:raise
    time.sleep(1)
  assert info['releaseTag']=='2026-12-04-10-07-17'
  data['releaseInfo']=info;data['status']='succeeded';save('origin-http-verified')
 except Exception as error:
  data['status']='failed';data['errorType']=type(error).__name__;save('failed-no-automatic-replay');raise
print(json.dumps(data))
'''
with (out/'restore-origin-v2-intent.json').open('x',encoding='utf8') as f:
 json.dump({'originalJob':j['id'],'originFingerprint':j['originFingerprint']},f)
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=90)
(out/'restore-origin-v2-output.private.json').write_text(json.dumps({'exitCode':v.returncode,'stdout':v.stdout.decode('utf8',errors='replace'),'stderr':v.stderr.decode('utf8',errors='replace')}),encoding='utf8')
assert v.returncode==0,'Origin restoration not confirmed; inspect original receipt, do not replay'
result=json.loads(v.stdout)
print(json.dumps({'status':result['status'],'steps':result['steps']}))
observation=r.observe('test')
(out/'restored-origin-observe.private.json').write_text(json.dumps(observation,indent=2),encoding='utf8')
assert observation['fingerprint']==j['originFingerprint'],'Restored full origin differs'
print(json.dumps({'fingerprint':observation['fingerprint'],'releaseTag':observation['releaseTag'],'backendHealth':observation['backendHealth'],'frontendHttpStatus':observation['frontendHttpStatus']}))
