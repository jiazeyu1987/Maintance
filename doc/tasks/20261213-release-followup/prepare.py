"""Pin the fetched candidate without overwriting concurrent main edits."""
import json,subprocess
from pathlib import Path
task=Path(__file__).resolve().parent
root=Path('C:/SpugHandoff/release')
private=root/'private/latest-followup-1213'
private.mkdir(exist_ok=True)
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
app=Path(config['repo']); mt=task.parents[2]
commit='838df3c84d00e8cef0d9ac584478144e632715c0'
def git(repo,*args):
    return subprocess.check_output(['git','-c','core.longpaths=true','-C',str(repo),*args])
assert git(app,'rev-parse','origin/int_main').decode().strip()==commit
before=git(app,'status','--porcelain','-z')
(private/'main-before.bin').write_bytes(before)
head=git(app,'rev-parse','HEAD').decode().strip()
changed=set(git(app,'diff','--name-only',head,commit).decode().splitlines())
dirty=set(git(app,'diff','HEAD','--name-only').decode().splitlines())
overlap=sorted(changed & dirty)
sync={'mainBefore':head,'candidate':commit,'overlappingDirtyPaths':overlap,'mainUpdated':False}
if not before:
    subprocess.run(['git','-C',str(app),'merge','--ff-only',commit],check=True)
    sync['mainUpdated']=True
else:
    sync['note']='Concurrent staged/unstaged changes retained; candidate fetched and isolated; main checkout not merged.'
assert git(app,'status','--porcelain','-z')==before
(task/'main-sync.json').write_text(json.dumps(sync,indent=2),encoding='utf-8')
records=[]
for repo,name,revision in [(app,'app-latest-1213-followup',commit),(mt,'mt-latest-1213-followup',git(mt,'rev-parse','HEAD').decode().strip())]:
    target=root/name
    assert target.parent.resolve()==root.resolve() and not target.exists()
    with (private/(name+'-create.log')).open('xb') as log:
        p=subprocess.run(['git','-c','core.longpaths=true','-C',str(repo),'worktree','add','--detach',str(target),revision],stdout=log,stderr=subprocess.STDOUT)
    assert p.returncode==0
    assert git(target,'rev-parse','HEAD').decode().strip()==revision
    assert not git(target,'status','--porcelain').strip()
    records.append({'path':str(target),'commit':revision,'producedNewCommits':False,'merged':False,'deleted':False})
    (task/'candidate-pin.json').write_text(json.dumps({'commit':commit,'worktrees':records},indent=2),encoding='utf-8')
    print(json.dumps(records[-1]),flush=True)
