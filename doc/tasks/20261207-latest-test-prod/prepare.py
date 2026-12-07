"""Create exact committed inputs for this authorized release only."""
import json
from pathlib import Path
import subprocess

task=Path(__file__).resolve().parent
root=Path('C:/SpugHandoff/release')
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
app=Path(config['repo']); maintenance=task.parents[2]
commit='ba733cc848c20c6e1050999fa3a3414291118f31'
private=root/'private/latest-test-prod-20261207';private.mkdir(exist_ok=False)

def git(repo,*args):
    return subprocess.check_output(['git','-c','http.proxy=http://127.0.0.1:7890','-C',str(repo),*args])

assert git(app,'rev-parse','origin/int_main').decode().strip()==commit
assert git(app,'rev-parse','HEAD').decode().strip()==commit
assert git(app,'branch','--show-current').decode().strip()=='int_main'
maintenance_commit=git(maintenance,'rev-parse','HEAD').decode().strip()
records=[]
for repo,name,revision in ((app,'app-latest-1207',commit),(maintenance,'mt-latest-1207',maintenance_commit)):
    target=root/name
    assert not target.exists() and target.parent.resolve()==root.resolve()
    result=subprocess.run(['git','-c','core.longpaths=true','-C',str(repo),'worktree','add','--detach',str(target),revision],capture_output=True)
    (private/(name+'-create.log')).write_bytes(result.stdout+result.stderr)
    assert result.returncode==0,'Inspect private creation log'
    assert git(target,'rev-parse','HEAD').decode().strip()==revision
    assert not git(target,'status','--porcelain').strip()
    record=dict(path=str(target),commit=revision,status='PASS',producedNewCommits=False)
    records.append(record);print(json.dumps(record),flush=True)
(task/'candidate-pin.json').write_text(json.dumps(dict(commit=commit,maintenanceCommit=maintenance_commit,worktrees=records),indent=2),encoding='utf-8')
