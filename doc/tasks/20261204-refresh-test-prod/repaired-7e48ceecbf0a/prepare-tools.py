"""Bind reviewed test deployment helpers to this build's own sealed package."""
import hashlib
import json
import re
import sqlite3
import subprocess
from pathlib import Path

task=Path(__file__).parent
root=Path('C:/SpugHandoff/release')
old=root/'private/latest-test-prod-20261204/repaired-e72db17d'
out=root/'private/refresh-test-prod-20261204/repaired-7e48ceecbf0a'
submission=json.loads((out/'build-submission.json').read_text(encoding='utf-8'))
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    row=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(submission['id'],)).fetchone()
job=json.loads(row[0])
if job['status'] != 'succeeded':
    recovery_submission=json.loads((out/'resume-sealed-submission.json').read_text(encoding='utf-8'))
    with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
        recovered=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(recovery_submission['id'],)).fetchone()
    recovery=json.loads(recovered[0])
    assert recovery['status']=='succeeded' and recovery['originalBuildJobId']==job['id']
    assert recovery['releaseTag']==job['releaseTag']
    assert job['resolution']['jobId']==recovery['id']
    assert job['buildWorktreeCleanup']['status']=='passed'
    assert recovery['result']['packageSha256']==job['sealedPackage']['packageSha256']
tag=job['releaseTag']
assert re.fullmatch(r'\d{4}-\d\d-\d\d-\d\d-\d\d-\d\d',tag)
manifest=json.loads((root/'state/packages'/tag/'manifest.json').read_text(encoding='utf-8'))
commit='7e48ceecbf0aa7b1c13f3e30b9250dea607a10f8'
assert manifest['gitCommit']==commit and manifest['releaseTag']==tag
pins=[]
for name in ('test-actions.py','scheduler-control.cjs','drain-poll.py','final-runtime.py','pages-test/menu-page-check.cjs'):
    source=old/name
    dest=out/name
    assert not dest.exists(), 'Preserve existing helper and receipts'
    text=source.read_text(encoding='utf-8')
    text=text.replace('latest-test-prod-20261204/repaired-e72db17d','refresh-test-prod-20261204/repaired-7e48ceecbf0a')
    text=text.replace('2026-12-04-10-07-17',tag).replace('e72db17db409b32230987c178be703f882dff845',commit)
    text=text.replace('test-repaired-e72db17d','test-refresh-7e48ceecbf0a')
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(text,encoding='utf-8')
    if dest.suffix=='.py':compile(text,str(dest),'exec')
    else:subprocess.run(['C:/Users/D01021/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe','--check',str(dest)],check=True)
    pins.append(dict(path=str(dest),sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
(task/'helper-pins.json').write_text(json.dumps(dict(releaseTag=tag,commit=commit,files=pins),indent=2),encoding='utf-8')
audit_source=(task.parent.parent/'20261204-latest-test-prod/repaired-e72db17d/audit-package.py').read_text(encoding='utf-8')
audit_source=audit_source.replace('mt-latest-1204','mt-refresh-1204').replace('2026-12-04-10-07-17',tag).replace('e72db17db409b32230987c178be703f882dff845',commit)
assert not (task/'audit-package.py').exists()
(task/'audit-package.py').write_text(audit_source,encoding='utf-8')
print(json.dumps(dict(releaseTag=tag,commit=commit,helpers=len(pins))))
