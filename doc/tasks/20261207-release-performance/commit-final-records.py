"""Stage this task's records and only its lines in the shared request log."""
from pathlib import Path
import subprocess

repo = Path(__file__).resolve().parents[3]
task_name = 'doc/tasks/20261207-release-performance'
shared_name = 'docs/request-command-log.md'


def git(*args, data=None):
    return subprocess.run(['git', '-C', str(repo), *args], input=data, capture_output=True,
                          check=True).stdout


assert not git('diff', '--cached', '--name-only'), 'Unrelated staged changes'
shared = repo / shared_name
working = shared.read_bytes()
lines = working.decode('utf-8').splitlines()
owned, = [line for line in lines if line.startswith('- 2026-12-07 release-performance:')]
completion = '- 2026-12-07 release-performance-completed: 已启用增量状态、候选容量门禁和清理续办；613任务/72包原历史保持，保存中位21.18s→0.905s；261项组合/交接、57项安装态、45项融合验证通过，合回int_main且自有工作区已删除。备份策略保持，整次发布耗时待真实发布验证；证据doc/tasks/20261207-release-performance/。'
assert completion not in working.decode('utf-8'), 'Completion entry already exists'
with shared.open('ab') as stream:
    stream.write((('' if working.endswith(b'\n') else '\n') + completion + '\n').encode('utf-8'))
assert shared.read_bytes().startswith(working), 'Other working log contents changed'
head = git('show', 'HEAD:' + shared_name).decode('utf-8')
assert owned not in head and completion not in head
staged = head + ('' if head.endswith('\n') else '\n') + owned + '\n' + completion + '\n'
oid = git('hash-object', '-w', '--stdin', data=staged.encode('utf-8')).decode().strip()
git('update-index', '--cacheinfo', '100644,' + oid + ',' + shared_name)
git('add', '--', task_name)
names = git('diff', '--cached', '--name-only').decode().splitlines()
assert all(name == shared_name or name.startswith(task_name + '/') for name in names)
git('diff', '--cached', '--check')
print(git('commit', '-m', '记录: 发布性能优化收尾完成').decode('utf-8'))
print(git('rev-parse', 'HEAD').decode())
