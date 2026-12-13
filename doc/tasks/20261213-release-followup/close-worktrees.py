import json,sys
from pathlib import Path
task=Path(__file__).resolve().parent
root=Path('C:/SpugHandoff/release')
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
from build_worktree_cleanup import cleanup_build_worktree
state=read_state(root/'state/state.sqlite3')
assert not any(j['status'] in ('running','queued') for j in state['jobs'])
tag='2026-12-13-22-44-50'
package=next(p for p in state['packages'] if p['releaseTag']==tag)
assert package['stage']=='prod-accepted'
for env in ('test','prod'):
    report=json.loads((task/(env+'-runtime-audit.json')).read_text('utf-8'))
    assert report['status']=='PASS' and report['releaseTag']==tag and report['maintenance'] is False
build=next(j for j in state['jobs'] if j['id']=='JOB-7f9bb2a437')
assert build['status']=='succeeded' and build['buildWorktreeCleanup']['status']=='passed'
pin=json.loads((task/'candidate-pin.json').read_text('utf-8'))
repos={'app-latest-1213-followup':'C:/Users/D01021/Documents/ChatGPT/IntRuoyi','mt-latest-1213-followup':'C:/Users/D01021/Documents/ChatGPT/Maintance'}
selected=sys.argv[1]
assert selected in repos
item=next(x for x in pin['worktrees'] if Path(x['path']).name==selected)
target=Path(item['path']).resolve()
assert target.parent==root.resolve() and target.name==selected
proof_path=task/(selected+'-cleanup.json')
prior=json.loads(proof_path.read_text('utf-8')) if proof_path.exists() else None
def save(value):
    proof_path.write_text(json.dumps(value,indent=2),encoding='utf-8')
result=cleanup_build_worktree(repos[selected],str(target),str(root),item['commit'],prior_proof=prior,before_remove=save,wait_seconds=45)
save(result)
assert result['status']=='passed' and result['physicalPathExists'] is False and result['registeredAfter'] is False
item.update(deleted=True,producedNewCommits=False,merged=False)
(task/'candidate-pin.json').write_text(json.dumps(pin,indent=2),encoding='utf-8')
print(json.dumps(result))
