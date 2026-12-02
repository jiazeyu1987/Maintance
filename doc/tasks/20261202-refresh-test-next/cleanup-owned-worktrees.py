"""Post-verification cleanup of this task's exact detached checkouts."""
import json,sqlite3,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release')
out=root/'private/refresh-test-20261202'
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from build_worktree_cleanup import cleanup_build_worktree
commit='82e01988789eadbbcf567637fcbb77ee17246f81'
tag='2026-12-02-22-39-51'
runtime=json.loads((out/'test-final-runtime-verification.json').read_text(encoding='utf-8'))
assert runtime['status']=='PASS' and runtime['releaseTag']==tag and runtime['gitCommit']==commit
review=json.loads((out/'pages-test/menu-page.review.json').read_text(encoding='utf-8'))
assert review['status'] in ('PASS','PASS_WITH_OBSERVATIONS') and review['releaseTag']==tag
receipt=json.loads((out/'scheduler-test-audit-20261202.private.json').read_text(encoding='utf-8'))
assert receipt['releaseTag']==tag and set(receipt['changed'])==set(receipt['restored']) and not receipt.get('intent')
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
    jobs=[json.loads(row[0]) for row in db.execute("SELECT j.value FROM release_state s,json_each(s.payload,'$.jobs') j WHERE json_extract(j.value,'$.id') IN ('JOB-e942328408','JOB-0737a74061','JOB-895ad6b3f6')")]
old=next(j for j in jobs if j['id']=='JOB-e942328408')
new=next(j for j in jobs if j['id']=='JOB-0737a74061')
assert old['status']=='failed' and old['payload']['commit']==commit
resume=next(j for j in jobs if j['id']=='JOB-895ad6b3f6')
assert new['status']=='failed' and new['payload']['commit']==commit
assert resume['status']=='succeeded' and resume['originalBuildJobId']==new['id']
assert new['resolution']['jobId']==resume['id'] and resume['releaseTag']==tag
assert new['buildWorktreeCleanup']['status']=='passed' and not Path(new['buildWorktree']).exists()
repo=Path('C:/Users/D01021/Documents/ChatGPT/IntRuoyi')
for label,target,parent in [('failed-build',root/'build/2026-12-02-21-27-40',root/'build'),('precheck',root/'refresh-test-20261202',root)]:
    proofpath=out/('cleanup-'+label+'.json')
    prior=json.loads(proofpath.read_text(encoding='utf-8')) if proofpath.exists() else None
    def save(value):
        proofpath.write_text(json.dumps(value,indent=2),encoding='utf-8')
    result=cleanup_build_worktree(repo,target,parent,commit,prior_proof=prior,before_remove=save)
    save(result)
    print(json.dumps(result),flush=True)
