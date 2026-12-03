import json,subprocess,sys
from pathlib import Path
sys.path.insert(0,'C:/SpugHandoff/release/source/ops/spug/release-center')
from build_worktree_cleanup import cleanup_build_worktree
root=Path('C:/SpugHandoff/release/private/promote-223951-20261203')
assert json.loads((root/'prod-final-runtime-verification.json').read_bytes())['status']=='PASS'
assert json.loads((root/'scheduler-prod-restore.review.json').read_bytes())['status']=='PASS_WITH_OBSERVATIONS'
repo='C:/Users/D01021/Documents/ChatGPT/Maintance'
commit='9bc882398a536c869dd8dba447f7f50e22581b22'
subprocess.run(['git','-C',repo,'merge-base','--is-ancestor',commit,'int_main'],check=True)
out=root/'maintenance-cleanup.json'
prior=json.loads(out.read_bytes()) if out.exists() else None
def save(v):out.write_text(json.dumps(v,indent=2),encoding='utf-8')
result=cleanup_build_worktree(repo,'C:/SpugHandoff/release/prod-223951-20261203','C:/SpugHandoff/release',commit,prior_proof=prior,before_remove=save)
save(result)
print(json.dumps(result))
