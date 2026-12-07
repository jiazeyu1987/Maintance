"""Commit only this task's verified records and its own shared-log lines."""
import json
from pathlib import Path
import subprocess

task=Path(__file__).resolve().parent;repo=task.parents[2]
task_name=task.relative_to(repo).as_posix();shared_name='docs/request-command-log.md'
assert '\ncompleted' in (task/'task.md').read_text('utf-8')
pin=json.loads((task/'package-pin.json').read_text('utf-8'))
for name in ('app-latest-1207','mt-latest-1207'):
    proof=json.loads((task/(name+'-cleanup.json')).read_text('utf-8'))
    assert proof['status']=='passed' and proof['physicalPathExists'] is False and proof['registeredAfter'] is False
audit=json.loads(Path('C:/SpugHandoff/release/private/latest-test-prod-20261207/task-records-audit.private.json').read_text('utf-8'))
assert audit['status']=='PASS'
def git(*args,data=None):
    return subprocess.run(['git','-C',str(repo),*args],input=data,capture_output=True,check=True).stdout
assert not git('diff','--cached','--name-only'),'Unrelated staged changes'
shared=repo/shared_name;working=shared.read_bytes();lines=working.decode('utf-8').splitlines()
owned,=[line for line in lines if line.startswith('- 2026-12-07 latest-test-prod:')]
completion='- 2026-12-07 latest-test-prod-completed: 最新提交'+pin['gitCommit']+'已封存为'+pin['releaseTag']+'，测试验证后同包晋级正式；运行身份、数据库合同、真实页面、原调度恢复及自有工作区清理均通过。证据doc/tasks/20261207-latest-test-prod/；耗时见release-timings.json。'
assert completion not in working.decode('utf-8')
with shared.open('ab') as stream:stream.write((('' if working.endswith(b'\n') else '\n')+completion+'\n').encode('utf-8'))
assert shared.read_bytes().startswith(working)
head=git('show','HEAD:'+shared_name).decode('utf-8')
assert owned not in head and completion not in head
staged=head+('' if head.endswith('\n') else '\n')+owned+'\n'+completion+'\n'
oid=git('hash-object','-w','--stdin',data=staged.encode('utf-8')).decode().strip()
git('update-index','--cacheinfo','100644,'+oid+','+shared_name)
git('add','--',task_name)
names=git('diff','--cached','--name-only').decode().splitlines()
assert all(name==shared_name or name.startswith(task_name+'/') for name in names)
git('diff','--cached','--check')
print(git('commit','-m','记录: 最新版本测试发布及正式晋级完成').decode('utf-8'))
print(git('rev-parse','HEAD').decode())
