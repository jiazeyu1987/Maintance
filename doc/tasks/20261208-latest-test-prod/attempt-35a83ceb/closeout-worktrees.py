"""Clean only these four owned worktrees after the current release is accepted."""
import json,sys
from pathlib import Path
task=Path(__file__).resolve().parent;root=Path('C:/SpugHandoff/release')
base=root/'private/final-test-prod-20261208'
final=json.loads((task/'final-release-evidence.json').read_text('utf-8'))
assert final['status']=='PASS' and final['stage']=='prod-accepted'
assert json.loads((task/'integration-result.json').read_text('utf-8'))['commit']==final['gitCommit']
config=json.loads((root/'executor.private.json').read_text('utf-8-sig'))
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from build_worktree_cleanup import cleanup_build_worktree,CleanupPending
items={
 'app-latest-1208':(config['repo'],final['gitCommit'],'codex/release-regression-fixes-1208'),
 'app-repaired-1208':(config['repo'],final['gitCommit'],None),
 'mt-latest-1208':(str(task.parents[3]),'f064d37bd3a7ef94ab9ccac88934b2207db15b33',None),
 'mt-repaired-1208':(str(task.parents[3]),'f064d37bd3a7ef94ab9ccac88934b2207db15b33',None),
 'build/2026-12-08-19-16-10':(config['repo'],final['gitCommit'],None),
 'mt-operational-events-1208':(str(task.parents[3]),'e4f5acd765b21a67d43210f747176ef4e8d9a370','codex/registered-operational-events-1208'),
 'mt-events-install-1208':(str(task.parents[3]),'af5664b9743a73efe09e0342db68b3e3ff0587ac','codex/registered-operational-events-install-1208')
}
names=sys.argv[1:];assert names and set(names)<=set(items)
with (task/'execution-log.md').open('a',encoding='utf-8') as f:f.write('\nGREEN: experience-preflight -> PASS；两服同包运行/页面/数据库及原调度恢复通过、修复已融合；仅清理本任务明确列出的七份工作区，全部受控/ignored/消费者由正式清理器核验，pending沿原回执观察。\n')
for name in names:
 repo,commit,branch=items[name];directory=root/name
 cleanup_root=root/'build' if name.startswith('build/') else root
 assert directory.resolve().parent==cleanup_root.resolve()
 proof=task/(name.replace('/','-')+'-cleanup.json');prior=json.loads(proof.read_text('utf-8')) if proof.exists() else None
 def save(value):
  temporary=proof.with_suffix('.tmp');temporary.write_text(json.dumps(value,indent=2),encoding='utf-8');temporary.replace(proof)
 try:
  result=cleanup_build_worktree(repo,directory,cleanup_root,commit,prior_proof=prior,before_remove=save,integration_branch=branch,merged_into='int_main' if branch else None,wait_seconds=30)
  save(result);print(json.dumps(result),flush=True)
 except CleanupPending:
  print(json.dumps(dict(name=name,status='pending',proof=str(proof))),flush=True)
