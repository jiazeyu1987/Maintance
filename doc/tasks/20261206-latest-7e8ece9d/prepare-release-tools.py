"""Generate this release's helpers from reviewed prior helpers, never receipts."""
import hashlib,json,sqlite3,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
prior=task.parent/'20261206-refresh-test-prod';old=root/'private/refresh-test-prod-20261206'
out=root/'private/latest-7e8ece9d-20261206'
commit=json.loads((task/'candidate-pin.json').read_text('utf8'))['commit']
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
job=next(j for j in state['jobs'] if j['id']=='JOB-c82ea26c5b')
if job['status']!='succeeded':
    recovery=next(j for j in state['jobs'] if j['id']=='JOB-478822d906')
    assert job['status']=='failed' and recovery['status']=='succeeded'
    assert job['resolution']['jobId']==recovery['id']
    assert recovery['releaseTag']==job['releaseTag']
    assert job['sealedPackage']['gitCommit']==commit
tag=job['releaseTag'];pkg=next(p for p in state['packages'] if p['releaseTag']==tag)
assert pkg['stage']=='built' and pkg['gitCommit']==commit
assert pkg['packageSha256']==job['sealedPackage']['packageSha256']
assert pkg['manifestSha256']==job['sealedPackage']['manifestSha256']
manifest=root/'state/packages'/tag/'manifest.json';m=json.loads(manifest.read_text('utf8'))
assert m['gitCommit']==commit and m['releaseTag']==tag
assert hashlib.sha256(manifest.read_bytes()).hexdigest()==pkg['manifestSha256']
assert job['buildWorktreeCleanup']['status']=='passed'
replacements=[('refresh-test-prod-20261206','latest-7e8ece9d-20261206'),('2026-12-06-02-11-47',tag),('1cb7cb3f1ced0ff3f57f33ba11bc4664633b19d2',commit),('test-refresh-1cb7cb3f1','test-latest-7e8ece9d'),('mt-refresh-1206','mt-latest-7e8ece9d'),('b26cde9024a886510aa5e9536ba83d7d12ae4948ffd6490d7102e91147f32ab1',pkg['packageSha256']),('3b8bd4fd90885b77c5ceb837fe53f8b78265f23eee1975e02b8dddaecf1c219c',pkg['manifestSha256'])]
pins=[]
def prepare(source,dest,extra=()):
    s=source.read_text('utf8')
    for a,b in replacements+list(extra):s=s.replace(a,b)
    dest.parent.mkdir(exist_ok=True,parents=True)
    with dest.open('x',encoding='utf8') as f:f.write(s)
    if dest.suffix=='.py':compile(s,str(dest),'exec')
    else:subprocess.run(['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(dest)],check=True)
    pins.append(dict(path=str(dest),sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
for name in ['test-actions.py','scheduler-control.cjs','drain-poll.py','pages-test/menu-page-check.cjs','prod/scheduler-control.cjs','prod/drain-poll.py','prod/pages-prod-acceptance/menu-page-check.cjs']:
    prepare(old/name,out/name)
for name in ['audit-package.py','prod-actions.py','verify-release.py','observe-deployment.py','continue-remote-process.py','watch-job.py']:
    prepare(prior/name,task/name)
prepare(prior/'audit-task-records.py',task/'audit-task-records.py')
prepare(prior/'commit-final-records.py',task/'commit-final-records.py',[
    ('20261206-refresh-test-prod','20261206-latest-7e8ece9d'),
    ('- 2026-12-06 refresh-test-prod:','- 2026-12-06 latest-7e8ece9d:')])
# Review always binds the new actual submission; observations still require inspection.
prepare(prior/'review-test-pages.py',task/'review-test-pages.py',[
    ("jobId='JOB-0be0fe263f'","jobId=json.loads((base/'publish-test-submission.json').read_text('utf8'))['id'] if env=='test' else json.loads((base/'promote-submission.json').read_text('utf8'))['id']"),
    ("jobId='JOB-a9cc90554d'","jobId=json.loads((base/'promote-submission.json').read_text('utf8'))['id']")])
(task/'helper-pins.json').write_text(json.dumps(dict(releaseTag=tag,commit=commit,packageSha256=pkg['packageSha256'],manifestSha256=pkg['manifestSha256'],files=pins),indent=2),encoding='utf8')
print(json.dumps(dict(status='PASS',releaseTag=tag,files=len(pins))))
