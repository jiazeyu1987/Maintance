"""Preserve local edits and create this release's two fixed clean checkouts."""
import hashlib
import json
from pathlib import Path
import subprocess

task=Path(__file__).resolve().parent
root=Path('C:/SpugHandoff/release')
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
app=Path(config['repo']); maintenance=task.parents[3]
private=root/'private/repaired-test-prod-20261208'
private.mkdir(exist_ok=False)
def git(repo,*args):
    return subprocess.check_output(['git','-c','http.proxy=http://127.0.0.1:7890','-C',str(repo),*args])
def snapshot():
    status=git(app,'status','--porcelain=v1','-z','--untracked-files=all')
    fields=status.decode('utf-8').split('\0'); pins={}; i=0
    while i<len(fields) and fields[i]:
        row=fields[i]; i+=1
        assert row[:2].strip() not in ('R','C'), 'Renamed dirty files require separate review'
        p=app/row[3:]
        pins[row[3:]]=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
    return dict(statusSha=hashlib.sha256(status).hexdigest(),files=pins,
                stagedSha=hashlib.sha256(git(app,'diff','--cached','--binary')).hexdigest())
commit=git(app,'rev-parse','origin/int_main').decode().strip()
assert commit=='589e9918a405c8fbc41d1d0363a4aab3c62c6a7e'
assert git(app,'branch','--show-current').strip()==b'int_main'
before=snapshot();old=git(app,'rev-parse','HEAD').decode().strip()
changed=git(app,'diff','--name-only',old,commit).decode().splitlines()
assert not set(changed)&set(before['files']), 'Candidate overlaps existing local edits'
(private/'main-before.json').write_text(json.dumps(before,indent=2),encoding='utf-8')
(task/'changed-files.json').write_text(json.dumps(changed,indent=2),encoding='utf-8')
run=subprocess.run(['git','-c','http.proxy=http://127.0.0.1:7890','-C',str(app),'merge','--ff-only',commit],capture_output=True)
(private/'fast-forward.log').write_bytes(run.stdout+run.stderr)
assert run.returncode==0, 'Fast-forward refused; see private log'
assert snapshot()==before, 'Local edits changed'
mc=git(maintenance,'rev-parse','HEAD').decode().strip(); records=[]
for repo,name,revision in ((app,'app-repaired-1208',commit),(maintenance,'mt-repaired-1208',mc)):
    target=root/name
    assert not target.exists() and target.resolve().parent==root.resolve()
    run=subprocess.run(['git','-c','http.proxy=http://127.0.0.1:7890','-c','core.longpaths=true','-C',str(repo),'worktree','add','--detach',str(target),revision],capture_output=True)
    (private/(name+'-create.log')).write_bytes(run.stdout+run.stderr)
    assert run.returncode==0, 'Worktree creation failed; inspect original command before retry'
    assert git(target,'rev-parse','HEAD').decode().strip()==revision
    assert not git(target,'status','--porcelain').strip()
    records.append(dict(path=str(target),commit=revision,initialClean=True,producedNewCommits=False))
    (task/'candidate-pin.json').write_text(json.dumps(dict(commit=commit,previousCommit=old,maintenanceCommit=mc,worktrees=records),indent=2),encoding='utf-8')
    print(json.dumps(records[-1]),flush=True)
