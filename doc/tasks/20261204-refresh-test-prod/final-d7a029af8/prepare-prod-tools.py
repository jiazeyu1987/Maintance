"""Bind reviewed production helpers to this successful build and independent audit."""
import hashlib, json, sqlite3, subprocess
from pathlib import Path
task=Path(__file__).parent
root=Path('C:/SpugHandoff/release')
base=root/'private/refresh-test-prod-20261204/final-d7a029af8'
audit=json.loads((task/'candidate-package-audit.json').read_text('utf8'))
pins=json.loads((task/'helper-pins.json').read_text('utf8'))
tag=pins['releaseTag'];commit=pins['commit']
assert audit['status']=='PASS' and audit['releaseTag']==tag and audit['gitCommit']==commit
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
pkg=next(p for p in state['packages'] if p['releaseTag']==tag)
assert pkg['gitCommit']==commit and pkg['manifestSha256']==audit['manifestSha256']
old=task.parent/'repaired-7e48ceecbf0a'
replacements=[('repaired-7e48ceecbf0a','final-d7a029af8'),('2026-12-04-22-47-37',tag),
('7e48ceecbf0aa7b1c13f3e30b9250dea607a10f8',commit),
('d388a622ca9c9b9f83bebc691826714317e98459c12dd495969d9ca57e1133db',pkg['packageSha256']),
('894ea51c7fe9bf89c65cde975d5766171b22b6d9dc30ac48ba9067b529f68a3c',pkg['manifestSha256']),
('refresh-224737-prod','refresh-'+tag+'-prod'),("['retry-publish']","['publish-test']"),
("j['status']=='running' or", "j['status'] in ('running','queued') or")]
outputs=[]
for name in ('prod-actions.py','verify-release.py'):
    content=(old/name).read_text('utf8')
    for a,b in replacements: content=content.replace(a,b)
    if name=='prod-actions.py':
        anchor="assert test['status']=='PASS' and test['releaseTag']==tag and test['gitCommit']==commit"
        assert anchor in content
        content=content.replace(anchor,anchor+"\ncontracts=json.loads((base/'database-contract-summary.json').read_text('utf8'))\nassert contracts['status']=='PASS' and contracts['releaseTag']==tag and contracts['packageSha256']==p['packageSha256']")
    if name=='verify-release.py':
        content=content.replace('from intruoyi_runtime import Runtime,ssh_source_bytes','from intruoyi_runtime import Runtime,ssh_source_bytes,package_identity')
        old_print="print(json.dumps({'contractReceipts':contracts}))"
        assert old_print in content
        content=content.replace(old_print,"""required={'after-migrations','before-backend-open','before-public-open'}
identity=package_identity(m)
assert all(c['status']=='PASS' and c['releaseTag']==tag and c['manifestSha256']==identity for c in contracts)
full=[c for c in contracts if c['scope']=='all']
assert required <= {c['phase'] for c in full}
assert all(len(c['checks'])==CHECK_COUNT and len(set(c['checks']))==CHECK_COUNT for c in full)
expected={c['id'] for c in m['databaseContract']['checks']}
assert all(set(c['checks'])==expected for c in full)
assert all(c['catalogSha256']==m['databaseContract']['catalog']['sha256'] for c in contracts)
summary=dict(status='PASS',environment=env,releaseTag=tag,packageIdentity=identity,manifestSha256=pkg['manifestSha256'],packageSha256=pkg['packageSha256'],phases=sorted({c['phase'] for c in full}),checksPerPhase=CHECK_COUNT)
(out/'database-contract-summary.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
print(json.dumps(summary))""".replace('CHECK_COUNT',str(audit['databaseChecks'])))
    compile(content,name,'exec')
    dest=task/name
    with dest.open('x',encoding='utf8') as f:f.write(content)
    outputs.append(dict(path=str(dest),sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
out=base/'prod';out.mkdir(exist_ok=True)
specs=[('scheduler-control.cjs','scheduler-control.cjs',[("environment!=='test'","environment!=='prod'")]),
('drain-poll.py','drain-poll.py',[("assert env == 'test'","assert env == 'prod'")]),
('pages-test/menu-page-check.cjs','pages-prod-acceptance/menu-page-check.cjs',[("http://172.30.30.58:8081","http://172.30.30.57:38084"),("environment:'test'","environment:'prod'")])]
for origin,target,changes in specs:
    content=(base/origin).read_text('utf8')
    for a,b in changes:
        assert content.count(a)==1,(origin,a)
        content=content.replace(a,b)
    dest=out/target;dest.parent.mkdir(exist_ok=True)
    with dest.open('x',encoding='utf8') as f:f.write(content)
    if dest.suffix=='.py':compile(content,str(dest),'exec')
    else:subprocess.run(['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(dest)],check=True)
    outputs.append(dict(path=str(dest),sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
(task/'prod-helper-pins.json').write_text(json.dumps(dict(releaseTag=tag,commit=commit,packageSha256=pkg['packageSha256'],manifestSha256=pkg['manifestSha256'],files=outputs),indent=2),encoding='utf8')
print(json.dumps(dict(releaseTag=tag,prepared=len(outputs))))
