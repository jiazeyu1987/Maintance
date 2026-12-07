"""Pin latest fetched commit and create exclusive full release checkouts."""
import json
from pathlib import Path
import subprocess

task=Path(__file__).resolve().parent
root=Path('C:/SpugHandoff/release')
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
app=Path(config['repo']);maintenance=task.parents[3]
private=root/'private/validated-test-prod-20261207'
private.mkdir(exist_ok=False)
def git(repo,*args):
    return subprocess.check_output(['git','-C',str(repo),*args]).decode('utf-8').strip()
commit=git(app,'rev-parse','origin/int_main')
assert commit=='b711b76a329bf79ea66d79e85c1ee404ad573c09'
assert git(app,'branch','--show-current')=='int_main'
old=git(app,'rev-parse','HEAD')
changed=git(app,'diff','--no-ext-diff','--name-only',old,commit).splitlines()
(task/'changed-files.json').write_text(json.dumps(changed,indent=2),encoding='utf-8')
result=subprocess.run(['git','-C',str(app),'merge','--ff-only',commit],capture_output=True)
(private/'main-fast-forward.log').write_bytes(result.stdout+result.stderr)
assert result.returncode==0,'Fast-forward refused; original edits preserved'
maintenance_commit=git(maintenance,'rev-parse','HEAD')
records=[]
for repo,name,revision in ((app,'app-validated-1207',commit),(maintenance,'mt-validated-1207',maintenance_commit)):
    target=root/name
    assert not target.exists() and target.parent.resolve()==root.resolve()
    result=subprocess.run(['git','-c','core.longpaths=true','-C',str(repo),'worktree','add','--detach',str(target),revision],capture_output=True)
    (private/(name+'-create.log')).write_bytes(result.stdout+result.stderr)
    assert result.returncode==0,'Inspect private creation log'
    assert git(target,'rev-parse','HEAD')==revision
    assert not git(target,'status','--porcelain')
    record=dict(path=str(target),commit=revision,status='PASS',producedNewCommits=False)
    records.append(record);print(json.dumps(record),flush=True)
(task/'candidate-pin.json').write_text(json.dumps(dict(commit=commit,previousCommit=old,maintenanceCommit=maintenance_commit,worktrees=records),indent=2),encoding='utf-8')
