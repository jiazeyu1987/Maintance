"""Commit task records while preserving unrelated shared-log edits."""
from pathlib import Path
import subprocess

repo=Path(__file__).resolve().parents[3]
def git(*args, data=None):
    return subprocess.run(['git','-C',str(repo),*args],input=data,capture_output=True,check=True).stdout
assert not git('diff','--cached','--name-only').strip()
relative='docs/request-command-log.md'
path=repo/relative
old=path.read_bytes()
entry='\n2026-12-08 parallel-test-preparation：用户授权合并主分支并验证。实现a87cf792已合入int_main；联合301项、真实服务恢复28项、合并后104项及UI回归通过。旧测试时钟/生命周期阻塞已修复，worktree与自有Docker资源已清理；未安装或发布。证据doc/tasks/20261207-parallel-test-preparation/。\n'
base=git('show','HEAD:'+relative)
blob=git('hash-object','-w','--stdin',data=base+entry.encode('utf-8')).decode().strip()
path.write_bytes(old+entry.replace('\n','\r\n' if b'\r\n' in old else '\n').encode('utf-8'))
git('add','--','doc/tasks/20261207-parallel-test-preparation')
git('update-index','--cacheinfo','100644',blob,relative)
names=git('diff','--cached','--name-only').decode().splitlines()
assert all(n==relative or n.startswith('doc/tasks/20261207-parallel-test-preparation/') for n in names)
git('diff','--cached','--check')
print(git('commit','-m','记录: 并行测试准备融合验证收口').decode('utf-8'))
assert path.read_bytes().startswith(old)
