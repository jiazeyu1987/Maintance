"""Bind existing reviewed release helpers to this build's verified identity."""
import hashlib,json,sqlite3,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release'); task=Path(__file__).parent
old=root/'private/refresh-test-prod-20261204/final-d7a029af8'
out=root/'private/refresh-test-prod-20261206'
prior=task.parent/'20261204-refresh-test-prod/final-d7a029af8'
tag='2026-12-06-02-11-47'; commit='1cb7cb3f1ced0ff3f57f33ba11bc4664633b19d2'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
job=next(j for j in state['jobs'] if j['id']=='JOB-726b8490e3')
assert job['releaseTag']==tag
if job['status']!='succeeded':
    recovery=next(j for j in state['jobs'] if j['id']==job['resolution']['jobId'])
    assert recovery['status']=='succeeded' and recovery['originalBuildJobId']==job['id']
    assert recovery['releaseTag']==tag and job['buildWorktreeCleanup']['status']=='passed'
    assert recovery['result']['packageSha256']==job['sealedPackage']['packageSha256']
pkg=next(p for p in state['packages'] if p['releaseTag']==tag)
assert pkg['gitCommit']==commit and pkg['stage']=='built'
m=json.loads((root/'state/packages'/tag/'manifest.json').read_text('utf8'))
assert m['gitCommit']==commit and m['releaseTag']==tag
assert hashlib.sha256((root/'state/packages'/tag/'manifest.json').read_bytes()).hexdigest()==pkg['manifestSha256']
replacements=[('refresh-test-prod-20261204/final-d7a029af8','refresh-test-prod-20261206'),
 ('2026-12-05-02-19-52',tag),('d7a029af8f0f920c486e783ae964cbdc31a736d5',commit),
 ('test-refresh-d7a029af8','test-refresh-1cb7cb3f1'),('20261204.private','20261206.private'),
 ('mt-refresh-1205','mt-refresh-1206'),
 ('e3aa91a323ffbe3dfe1b45e72a8ac754a8c2c311a7486caf8f515bc3f5ee3a01',pkg['packageSha256']),
 ('5d2ef706182692c93c90874fd52a135c839381bbc59fb428df9bfab89bdf7f81',pkg['manifestSha256'])]
pins=[]
def prepare(source,dest,extra=()):
    text=source.read_text('utf8')
    for a,b in replacements+list(extra): text=text.replace(a,b)
    dest.parent.mkdir(exist_ok=True,parents=True)
    with dest.open('x',encoding='utf8') as f:f.write(text)
    if dest.suffix=='.py': compile(text,str(dest),'exec')
    else: subprocess.run(['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(dest)],check=True)
    pins.append(dict(path=str(dest),sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
for name in ('test-actions.py','scheduler-control.cjs','drain-poll.py','final-runtime.py','pages-test/menu-page-check.cjs'):
    prepare(old/name,out/name)
for name in ('audit-package.py','prod-actions.py','verify-release.py'):
    extra=[]
    if name=='verify-release.py':
        n=len(m['databaseContract']['checks']);extra=[("==10",'=='+str(n)),('checksPerPhase=10','checksPerPhase='+str(n))]
    prepare(prior/name,task/name,extra)
prepare(old/'scheduler-control.cjs',out/'prod/scheduler-control.cjs',[("environment!=='test'","environment!=='prod'")])
prepare(old/'drain-poll.py',out/'prod/drain-poll.py',[("assert env == 'test'","assert env == 'prod'")])
prepare(old/'pages-test/menu-page-check.cjs',out/'prod/pages-prod-acceptance/menu-page-check.cjs',[("http://172.30.30.58:8081","http://172.30.30.57:38084"),("environment:'test'","environment:'prod'")])
(task/'helper-pins.json').write_text(json.dumps(dict(releaseTag=tag,commit=commit,packageSha256=pkg['packageSha256'],manifestSha256=pkg['manifestSha256'],files=pins),indent=2),encoding='utf8')
print(json.dumps(dict(status='PASS',releaseTag=tag,prepared=len(pins))))
