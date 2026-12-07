"""Commit this task's audited closeout records without staging unrelated edits."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

attempt = Path(__file__).resolve().parent
task = attempt.parent
repo = task.parents[2]
private = Path('C:/SpugHandoff/release/private/validated-test-prod-20261207')
task_name = task.relative_to(repo).as_posix()
shared_name = 'docs/request-command-log.md'
assert '\ncompleted' in (task / 'task.md').read_text(encoding='utf-8')
assert '\ncompleted' in (attempt / 'task.md').read_text(encoding='utf-8')
pin = json.loads((attempt / 'package-pin.json').read_text(encoding='utf-8'))
final = json.loads((attempt / 'final-release-evidence.json').read_text(encoding='utf-8'))
assert final['status'] == 'PASS' and final['releaseTag'] == pin['releaseTag']
for name in ('app-evening-1207', 'mt-evening-1207', 'app-repaired-1207',
             'mt-repaired-1207', 'app-validated-1207', 'mt-validated-1207'):
    proof = json.loads((attempt / (name + '-cleanup.json')).read_text(encoding='utf-8'))
    assert proof['status'] == 'passed' and not proof['physicalPathExists'] and not proof['registeredAfter']
    assert not (Path('C:/SpugHandoff/release') / name).exists()
sys.path.insert(0, 'C:/SpugHandoff/release/source/ops/spug/release-center')
from state_store import read_state
state = read_state(Path('C:/SpugHandoff/release/state/state.sqlite3'))
build = next(job for job in state['jobs'] if job['id'] == pin['buildJob'])
assert build['buildWorktreeCleanup']['status'] == 'passed'
assert not (Path('C:/SpugHandoff/release/build') / pin['releaseTag']).exists()
console = json.loads((attempt / 'console-closeout.json').read_text(encoding='utf-8'))
assert console['status'] == 'PASS'
audit = json.loads((private / 'task-records-audit.private.json').read_text(encoding='utf-8'))
assert audit['status'] == 'PASS'
for row in audit['files']:
    assert hashlib.sha256((task / row['path']).read_bytes()).hexdigest() == row['sha256']
assert {row['path'] for row in audit['files']} == {p.relative_to(task).as_posix() for p in task.rglob('*') if p.is_file()}

def git(*args, data=None):
    return subprocess.run(['git', '-C', str(repo), *args], input=data,
                          capture_output=True, check=True).stdout

assert not git('diff', '--cached', '--name-only'), 'Unrelated staged changes'
shared = repo / shared_name
working = shared.read_bytes()
text = working.decode('utf-8')
start = text.index('## 2026-12-07 evening-test-prod')
ending = '2026-12-07修复候选b711b76a验证：前端482项和后端911项全部通过，无失败/错误/跳过；965项迁移登记和test/prod构建条件通过。已按持续发布授权提交唯一构建JOB-4435fff518，原失败证据保持，尚未部署。'
end = text.index(ending, start) + len(ending)
owned = text[start:end].rstrip() + '\n'
assert hashlib.sha256(owned.replace('\r\n', '\n').encode('utf-8')).hexdigest() == 'd613b42ea4a7b19244d8ce7dc909bb0a946c5c19e8d043e38962b83feb21f328'
completion = '- evening-test-prod-completed: 提交' + pin['gitCommit'] + '封存为' + pin['releaseTag'] + '，测试服验证后同包晋级正式服；两服运行身份、数据库合同、真实页面和原调度恢复通过。六份验证工作区及构建工作区已核验清理，控制台保持稳定路径，原失败证据保留；任务doc/tasks/20261207-evening-test-prod/。'
assert completion not in text
with shared.open('ab') as stream:
    stream.write((('' if working.endswith(b'\n') else '\n') + completion + '\n').encode('utf-8'))
assert shared.read_bytes().startswith(working)
head = git('show', 'HEAD:' + shared_name).decode('utf-8')
assert '## 2026-12-07 evening-test-prod' not in head and completion not in head
staged = head + ('' if head.endswith('\n') else '\n') + '\n' + owned.replace('\r\n', '\n') + completion + '\n'
oid = git('hash-object', '-w', '--stdin', data=staged.encode('utf-8')).decode().strip()
git('update-index', '--cacheinfo', '100644,' + oid + ',' + shared_name)
git('add', '--', task_name)
names = git('diff', '--cached', '--name-only').decode().splitlines()
assert all(name == shared_name or name.startswith(task_name + '/') for name in names)
git('diff', '--cached', '--check')
print(git('commit', '-m', '记录: 修复版测试发布与正式晋级收口').decode('utf-8'))
print(git('rev-parse', 'HEAD').decode())
