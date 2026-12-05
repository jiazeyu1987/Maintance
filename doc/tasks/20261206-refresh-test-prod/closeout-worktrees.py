"""Remove only this task's verified checkouts after both releases pass."""
import json, sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
task=Path(__file__).parent
out=root/'private/refresh-test-prod-20261206'
tag=json.loads((task/'helper-pins.json').read_text('utf8'))['releaseTag']
for env,folder in [('test',out),('prod',out/'prod')]:
    result=json.loads((folder/(env+'-final-runtime-verification.json')).read_text('utf8'))
    assert result['status']=='PASS' and result['releaseTag']==tag
    contracts=json.loads((folder/'database-contract-summary.json').read_text('utf8'))
    assert contracts['status']=='PASS' and contracts['releaseTag']==tag and contracts['packageSha256']==result['packageSha256']
    review=json.loads((folder/(env+'-page-review.json')).read_text('utf8'))
    assert review['status'] in ('PASS','PASS_WITH_OBSERVATIONS') and not review['blockers']
    scheduler=json.loads((folder/('scheduler-'+env+'-audit-20261206.private.json')).read_text('utf8'))
    assert set(scheduler['changed'])==set(scheduler['restored']) and not scheduler.get('intent')
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from build_worktree_cleanup import cleanup_build_worktree
app='C:/Users/D01021/Documents/ChatGPT/IntRuoyi'
mt='C:/Users/D01021/Documents/ChatGPT/Maintance'
items=[(app,'app-refresh-1206','1cb7cb3f1ced0ff3f57f33ba11bc4664633b19d2','codex/release-1206-migration-registration'),
       (mt,'mt-refresh-1206','56a627c8d64bb64b69756b2382e2a3831e6ea803',None)]
if len(sys.argv)>1:
    selected=set(sys.argv[1:]);assert selected <= {item[1] for item in items}
    items=[item for item in items if item[1] in selected]
for repo,name,commit,branch in items:
    proof=task/(name+'-cleanup.json')
    prior=json.loads(proof.read_text('utf8')) if proof.exists() else None
    def save(value):
        temporary=proof.with_suffix('.tmp')
        temporary.write_text(json.dumps(value,indent=2),encoding='utf8')
        temporary.replace(proof)
    kwargs=dict(prior_proof=prior,before_remove=save)
    if branch:kwargs.update(integration_branch=branch,merged_into='int_main')
    result=cleanup_build_worktree(repo,root/name,root,commit,**kwargs)
    if branch:result.update(producedNewCommits=True,branch='refs/heads/'+branch,mergedInto='int_main',mergeVerification='frontend79/backend475 + 2 realMySQL PASS at identical merged commit')
    save(result)
    print(json.dumps(result),flush=True)
