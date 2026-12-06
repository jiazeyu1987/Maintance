"""Remove only this task's clean detached worktrees after verified release."""
import json,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
out=root/'private/latest-7e8ece9d-20261206'
pins=json.loads((task/'helper-pins.json').read_text('utf8'))
for env,folder in [('test',out/'test-retry1'),('prod',out/'prod')]:
    runtime=json.loads((folder/f'{env}-final-runtime-verification.json').read_text('utf8'))
    contract=json.loads((folder/'database-contract-summary.json').read_text('utf8'))
    review=json.loads((folder/f'{env}-page-review.json').read_text('utf8'))
    scheduler=json.loads((folder/f'scheduler-{env}-audit-20261206.private.json').read_text('utf8'))
    assert runtime['status']==contract['status']=='PASS' and runtime['releaseTag']==pins['releaseTag']
    assert runtime['packageSha256']==contract['packageSha256']==review['packageSha256']==pins['packageSha256']
    assert review['status'] in ('PASS','PASS_WITH_OBSERVATIONS') and not review['blockers']
    assert scheduler['releaseTag']==pins['releaseTag'] and set(scheduler['changed'])==set(scheduler['restored']) and not scheduler.get('intent')
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from build_worktree_cleanup import cleanup_build_worktree
source=json.loads((task/'candidate-pin.json').read_text('utf8'))
items=[('C:/Users/D01021/Documents/ChatGPT/IntRuoyi','app-latest-7e8ece9d',source['commit']),
       (str(task.parents[2]),'mt-latest-7e8ece9d',source['maintenanceCommit'])]
if len(sys.argv)>1:
    names=set(sys.argv[1:]);assert names<={item[1] for item in items}
    items=[i for i in items if i[1] in names]
for repo,name,commit in items:
    proof=task/(name+'-cleanup.json')
    prior=json.loads(proof.read_text('utf8')) if proof.exists() else None
    def save(result):
        temp=proof.with_suffix('.tmp');temp.write_text(json.dumps(result,indent=2),encoding='utf8');temp.replace(proof)
    result=cleanup_build_worktree(repo,root/name,root,commit,prior_proof=prior,before_remove=save)
    save(result);print(json.dumps(result),flush=True)
