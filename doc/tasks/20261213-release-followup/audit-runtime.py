import sys,json,hashlib,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');out=root/'private/latest-followup-1213'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from intruoyi_runtime import Runtime,ssh_source_bytes
from state_store import read_state
env,tag=sys.argv[1:3]
assert env in ('test','prod')
s=read_state(root/'state/state.sqlite3')
p=next(p for p in s['packages'] if p['releaseTag']==tag)
manifest_path=Path(p['directory'])/'manifest.json'
manifest=json.loads(manifest_path.read_text('utf-8'))
assert hashlib.sha256(manifest_path.read_bytes()).hexdigest()==p['manifestSha256']
assert manifest['gitCommit']=='838df3c84d00e8cef0d9ac584478144e632715c0'
r=Runtime(json.loads((root/'executor.private.json').read_text('utf-8-sig')))
profile=r.profile(env)
assert profile['host']=={'test':'172.30.30.58','prod':'172.30.30.57'}[env]
observation=r.observe(env)
(out/(env+'-'+tag+'-runtime.private.json')).write_text(json.dumps(observation),encoding='utf-8')
code="from pathlib import Path\nimport json\nlines=Path("+repr(profile['runtimeEnvironmentFile'])+").read_text('utf-8').splitlines()\nvalues=[x.split('=',1)[1] for x in lines if x.startswith('IMAGE_TAG=')]\nassert len(values)==1\nprint(json.dumps({'IMAGE_TAG':values[0]}))\n"
run=subprocess.run(['ssh',*r.ssh_options(),'root@'+profile['host'],profile['python']+' -'],input=ssh_source_bytes(code),capture_output=True,timeout=60)
assert run.returncode==0,'Runtime metadata read failed'
metadata=json.loads(run.stdout)
preaccept=sys.argv[3:]==['preaccept']
if preaccept:
    assert env=='prod' and observation['maintenance'] is True
    assert observation['backupSourceBindingPending'] is False and observation['runtimeOpeningPending'] is False
    assert metadata['IMAGE_TAG']=='2026-12-13-20-12-11' and observation['releaseTag']==tag
else:
    assert metadata['IMAGE_TAG']==observation['releaseTag']==tag
    assert observation['maintenance'] is False
    assert observation['backupSourceBindingPending'] is False and observation['runtimeOpeningPending'] is False
    assert observation['readOnly']==dict(read_only=False,super_read_only=False)
assert observation['backendHealth']['status']=='UP' and observation['frontendHttpStatus']==200
assert observation['images']=={role:manifest['images'][role]['id'] for role in ('backend','frontend')}
technical=p['outcomes'][env]['technical'];deploy=p['outcomes'][env]['deployment']
assert technical['status']=='passed' and deploy['status']=='succeeded'
job=next(j for j in s['jobs'] if j['id']==deploy['jobId'])
assert job['status']=='succeeded'
report={'status':'PASS','environment':env,'releaseTag':tag,'commit':manifest['gitCommit'],'packageSha256':p['packageSha256'],'manifestSha256':p['manifestSha256'],'deploymentJobId':job['id'],'IMAGE_TAG':metadata['IMAGE_TAG'],'backendHealth':'UP','frontendHttpStatus':200,'maintenance':observation['maintenance'],'images':observation['images'],'actualImageReferences':{role:observation['components'][role]['image'] for role in ('backend','frontend')},'schemaSha256':observation['schemaSha256'],'ledgerSha256':observation['ledgerSha256']}
if preaccept:
    report.update(status='READY_FOR_ACCEPTANCE',awaitingOpening=True,reason='Native finish_reopen aligns IMAGE_TAG and synchronizes source during accept-prod; final full audit still required')
Path(__file__).with_name(env+('-preaccept-audit.json' if preaccept else '-runtime-audit.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
