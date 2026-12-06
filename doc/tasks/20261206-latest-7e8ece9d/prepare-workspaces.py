"""Create fresh exact-source release worktrees; preserve existing source edits."""
import json,subprocess,sys
from pathlib import Path
task=Path(__file__).resolve().parent
root=Path('C:/SpugHandoff/release')
app=Path('C:/Users/D01021/Documents/ChatGPT/IntRuoyi');mt=task.parents[2]
commit='7e8ece9dcf3fd00a200ac2cd49936a9efde3aee9'
private=root/'private/latest-7e8ece9d-20261206';private.mkdir(exist_ok=False)
def git(repo,*args):return subprocess.check_output(['git','-c','http.proxy=http://127.0.0.1:7890','-C',str(repo),*args])
assert git(app,'rev-parse','origin/int_main').decode().strip()==commit
mtcommit=git(mt,'rev-parse','HEAD').decode().strip()
for repo,name,sha in [(app,'app-latest-7e8ece9d',commit),(mt,'mt-latest-7e8ece9d',mtcommit)]:
    target=root/name
    assert target.parent.resolve()==root.resolve() and not target.exists()
    result=subprocess.run(['git','-c','http.proxy=http://127.0.0.1:7890','-c','core.longpaths=true','-C',str(repo),'worktree','add','--detach',str(target),sha],capture_output=True)
    (private/(name+'-create.log')).write_bytes(result.stdout+result.stderr)
    assert result.returncode==0,'Inspect creation log'
    assert git(target,'rev-parse','HEAD').decode().strip()==sha
    assert not git(target,'status','--porcelain').strip()
    print(json.dumps(dict(path=str(target),commit=sha,status='PASS')),flush=True)
(task/'candidate-pin.json').write_text(json.dumps(dict(commit=commit,maintenanceCommit=mtcommit),indent=2),encoding='utf8')
old=task.parent/'20261206-refresh-test-prod'
for name in ['preflight-candidate.py','install-frontend.py','validate-candidate.py','integrate-candidate.py']:
    s=(old/name).read_text('utf8').replace('app-refresh-1206','app-latest-7e8ece9d').replace('mt-refresh-1206','mt-latest-7e8ece9d').replace('refresh-test-prod-20261206','latest-7e8ece9d-20261206')
    if name=='integrate-candidate.py':s=s.replace('18443d7804613295c2413602f5950243103df73b',commit)
    if name=='validate-candidate.py':s=s.replace("'d7a029af8'","'1cb7cb3f1'")
    if name=='preflight-candidate.py':s=s.replace('2026-12-04-10-07-17','2026-12-06-02-11-47')
    (task/name).write_text(s,encoding='utf8')
