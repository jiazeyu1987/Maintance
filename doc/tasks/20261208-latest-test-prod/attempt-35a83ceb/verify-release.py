import json,sys,sqlite3,subprocess,hashlib
from pathlib import Path
root=Path('C:/SpugHandoff/release');base=root/'private/final-test-prod-20261208'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes,package_identity
env=sys.argv[1];assert env in ('test','prod')
out=base if env=='test' else base/'prod/events-attempt'
r=Runtime(json.loads((root/'executor.private.json').read_text('utf8')));p=r.profile(env)
assert p['host']=={'test':'172.30.30.58','prod':'172.30.30.57'}[env]
pin=json.loads(Path(__file__).with_name('package-pin.json').read_text('utf-8'));tag=pin['releaseTag'];folder=root/'state/packages'/tag
m=json.loads((folder/'manifest.json').read_text('utf8'))
from state_store import read_state
state=read_state(root/'state/state.sqlite3')
pkg=next(x for x in state['packages'] if x['releaseTag']==tag)
names=['publish-test'] if env=='test' else ['promote','accept']
ids=[json.loads((out/(name+'-submission.json')).read_text('utf8'))['id'] for name in names]
jobs=[next(j for j in state['jobs'] if j['id']==jid) for jid in ids]
assert all(j['status']=='succeeded' and j['technicalVerification']['status']=='passed' for j in jobs)
r.operation_context.binding=(jobs[0],lambda:None)
operations=[entry for entry in jobs[0]['remoteOperations'] if entry['action']=='deploy' and entry['env']==env]
assert len(operations)==1
remote_operation=r.call(env,'inspect-operation',originalOperationId=operations[0]['operationId'],originalJobId=jobs[0]['id'])
(out/'final-deploy-operation.private.json').write_text(json.dumps(remote_operation,indent=2),encoding='utf8')
assert remote_operation['operationId']==operations[0]['operationId'] and remote_operation['jobId']==jobs[0]['id']
assert remote_operation['status']=='succeeded' and remote_operation['worker']=='stopped'
o=r.observe(env);(out/'final-observe.private.json').write_text(json.dumps(o,indent=2),encoding='utf8')
assert o['releaseTag']==tag and o['backendHealth']['status']=='UP' and o['frontendHttpStatus']==200
assert o['maintenance'] is False and not o['runtimeOpeningPending'] and not o.get('backupSourceBindingPending')
source=(root/'source/ops/spug/release-center/release_runtime_metadata.py').read_text('utf8')
code='import subprocess\n'+source+'\np='+repr(p)+'\nm='+repr(m['images'])+'\nexpected_tag='+repr(tag)+'''
_,raw=read_environment(p)
assert re.findall(rb'(?m)^IMAGE_TAG=([^\\r\\n]*)',raw)[0].decode()==expected_tag
images={}
for role in ('backend','frontend'):
 c=json.loads(subprocess.check_output(['docker','inspect',p[role]]))[0]
 i=json.loads(subprocess.check_output(['docker','image','inspect',m[role]['name']]))[0]
 assert c['State']['Running'] and c['Image']==i['Id']==m[role]['id'] and m[role]['name'] in i['RepoTags']
 images[role]=dict(name=m[role]['name'],imageId=i['Id'])
print(json.dumps(images))
'''
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=45)
assert v.returncode==0,'Remote images/env identity mismatch'
assert hashlib.sha256((folder/'manifest.json').read_bytes()).hexdigest()==pkg['manifestSha256']==pin['manifestSha256']
assert m['gitCommit']==pin['gitCommit']
report=dict(status='PASS',environment=env,releaseTag=tag,gitCommit=m['gitCommit'],operation='SUCCESS',jobs=ids,packageSha256=pkg['packageSha256'],manifestSha256=pkg['manifestSha256'],IMAGE_TAG=tag,images=json.loads(v.stdout),backendHealth='UP',frontendHttpStatus=200,maintenance=False,runtimeOpeningPending=False,backupSourceBindingPending=False)
report['remoteOperationId']=remote_operation['operationId']
report['remoteOperationStatus']=remote_operation['status']
report['remoteWorker']=remote_operation['worker']
(out/(env+'-final-runtime-verification.json')).write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report))
# Bind the original deployment attempt directory, never a guessed shared stage.
r.operation_context.binding=(jobs[0],lambda:None);bound=r.profile(env)
code='import json\nfrom pathlib import Path\np=Path('+repr(bound['stagingRoot']+'/'+tag)+')\nprint(json.dumps([json.loads(f.read_text()) for f in p.glob("database-contract-*.json")]))\n'
v=subprocess.run(['ssh',*r.ssh_options(),'root@'+p['host'],p['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=45)
assert v.returncode==0,'Contract receipt collection failed'
contracts=json.loads(v.stdout)
(out/'database-contract-receipts.json').write_text(json.dumps(contracts,indent=2),encoding='utf8')
required={'after-migrations','before-backend-open','before-public-open'}
identity=package_identity(m)
assert all(c['status']=='PASS' and c['releaseTag']==tag and c['manifestSha256']==identity for c in contracts)
full=[c for c in contracts if c['scope']=='all']
assert required <= {c['phase'] for c in full}
assert all(len(c['checks'])==len(set(c['checks'])) for c in full)
expected={c['id'] for c in m['databaseContract']['checks']}
assert all(set(c['checks'])==expected for c in full)
assert all(c['catalogSha256']==m['databaseContract']['catalog']['sha256'] for c in contracts)
summary=dict(status='PASS',environment=env,releaseTag=tag,packageIdentity=identity,manifestSha256=pkg['manifestSha256'],packageSha256=pkg['packageSha256'],phases=sorted({c['phase'] for c in full}),checksPerPhase=len(expected))
(out/'database-contract-summary.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
print(json.dumps(summary))
