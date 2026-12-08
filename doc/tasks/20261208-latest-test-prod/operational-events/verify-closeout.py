"""Check task-owned cleanup, stable executor, and nonsecret publication records."""
import hashlib,json,subprocess,sys
from pathlib import Path
import psutil
task=Path(__file__).resolve().parent.parent;attempt=task/'attempt-35a83ceb';root=Path('C:/SpugHandoff/release')
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
c=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
state=read_state(root/'state/state.sqlite3')
assert not any(j['status'] in ('running','queued') for j in state['jobs'])
report=json.loads((attempt/'final-release-evidence.json').read_text('utf-8'));assert report['status']=='PASS'
assert json.loads((task/'operational-events/preservation-result.json').read_text('utf-8'))['status']=='PASS'
names=['app-latest-1208','app-repaired-1208','mt-latest-1208','mt-repaired-1208','mt-operational-events-1208','mt-events-install-1208','build/2026-12-08-19-16-10']
cleanup=[]
for name in names:
    p=json.loads((attempt/(name.replace('/','-')+'-cleanup.json')).read_text('utf-8'))
    assert p['status']=='passed' and not p['registeredAfter'] and not p['physicalPathExists'] and not (root/name).exists()
    cleanup.append(dict(path=name,commit=p['commit'],status=p['status']))
assert json.loads((attempt/'build-cleanup-final.json').read_text('utf-8'))['status']=='passed'
slot=json.loads((attempt/'slot-release-result.json').read_text('utf-8'));assert slot['status']=='PASS' and not slot['active']
installed=json.loads((task/'operational-events/registration-installation-result.json').read_text('utf-8'))
p=psutil.Process(installed['newPid']);assert p.create_time()==installed['newCreated']
assert Path(p.cwd())==root/'source/ops/spug/release-center'
assert any(x.status==psutil.CONN_LISTEN and x.laddr.port==18112 for x in p.net_connections(kind='tcp'))
assert all(x.name().lower()=='conhost.exe' for x in p.children(recursive=True))
pins={}
for name in ('installation-result.json','registration-installation-result.json'):
    pins.update(json.loads((task/'operational-events'/name).read_text('utf-8'))['candidateSha256'])
for name,pin in pins.items():assert hashlib.sha256((root/'source'/name).read_bytes()).hexdigest()==pin
secrets=[]
def walk(value):
    if isinstance(value,dict):
        for key,v in value.items():
            if any(k in key.lower() for k in ('password','secret','token','bridgekey','privatekey')) and isinstance(v,str) and len(v)>5:secrets.append(v)
            walk(v)
    elif isinstance(value,list):
        for v in value:walk(v)
walk(c);walk(json.loads((root/'private/loginCredentials.json').read_text('utf-8-sig')))
paths=[]
for f in task.rglob('*'):
    if not f.is_file():continue
    assert f.suffix in ('.md','.json','.py','.ps1','.cjs'),f.name
    text=f.read_text('utf-8')
    assert not any(secret in text for secret in secrets),'Protected credential in '+str(f)
    assert ('-----BEGIN '+'PRIVATE KEY-----') not in text
    paths.append(str(f.relative_to(task)))
result=dict(status='PASS',releaseTag=report['releaseTag'],ownedWorktrees=cleanup,successfulBuildRemoved=True,slotReleased=True,
 stableExecutor=dict(pid=p.pid,createTime=p.create_time(),cwd=p.cwd(),port=18112,sourcePinsVerified=True),
 taskFiles=len(paths),protectedCredentialScan='PASS',activeJobs=0,scope='Test and production only; original ERP event and timezone preserved')
(task/'closeout-verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
