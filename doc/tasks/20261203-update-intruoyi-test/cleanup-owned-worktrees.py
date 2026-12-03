import json,sqlite3,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
task=Path(__file__).parent
out=root/'private/update-test-20261203'
binding=json.loads((task/'release-binding.json').read_text(encoding='utf-8'))
commit=binding['commit']
tag=binding['releaseTag']
def read(name):
    return json.loads((out/name).read_text(encoding='utf-8'))
runtime=read('test-final-runtime-verification.json')
assert runtime['status']=='PASS' and runtime['releaseTag']==tag and runtime['gitCommit']==commit
review=read('pages-test/menu-page.review.json')
assert review['status'] in ('PASS','PASS_WITH_OBSERVATIONS') and review['releaseTag']==tag and not review['blockers']
receipt=read('scheduler-test-audit-20261203.private.json')
assert receipt['releaseTag']==tag and set(receipt['changed'])==set(receipt['restored']) and not receipt.get('intent')
assert read('scheduler-test-restore.review.json')['status'] in ('PASS','PASS_WITH_OBSERVATIONS')
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    row=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(binding['buildJobId'],)).fetchone()
    build=json.loads(row[0])
assert build['status']=='failed' and build['releaseTag']==tag and build['payload']['commit']==commit
resume=read('resume-sealed-submission.json')
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    row=db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id')=?",(resume['id'],)).fetchone()
    resumed=json.loads(row[0])
assert resumed['status']=='succeeded' and resumed['originalBuildJobId']==build['id'] and resumed['releaseTag']==tag
assert build['resolution']['jobId']==resumed['id']
assert build['buildWorktreeCleanup']['status']=='passed' and not Path(build['buildWorktree']).exists()
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from build_worktree_cleanup import cleanup_build_worktree
targets=[('application',Path('C:/Users/D01021/Documents/ChatGPT/IntRuoyi'),root/'app-test-1203',commit,dict(integration_branch='codex/update-intruoyi-test-20261203',merged_into='int_main')),
         ('maintenance',Path('C:/Users/D01021/Documents/ChatGPT/Maintance'),root/'mt-test-1203','d5f834fc4b4c1a0f34fd1b8f4dbe070a805a40ea',{})]
for label,repo,target,sha,kwargs in targets:
    proofpath=out/('cleanup-'+label+'.json')
    prior=json.loads(proofpath.read_text(encoding='utf-8')) if proofpath.exists() else None
    def save(value):
        proofpath.write_text(json.dumps(value,indent=2),encoding='utf-8')
    result=cleanup_build_worktree(repo,target,root,sha,prior_proof=prior,before_remove=save,**kwargs)
    if label=='application':
        result.update(producedNewCommits=True,mergedInto='int_main',mergedCommit=commit)
    save(result)
    print(json.dumps(result),flush=True)
