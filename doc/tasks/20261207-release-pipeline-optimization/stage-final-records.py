"""Stage only this task's records, preserving unrelated shared-log edits."""
from pathlib import Path
import subprocess

repo=Path(__file__).resolve().parents[3]
task='doc/tasks/20261207-release-pipeline-optimization'
log='docs/request-command-log.md'
def git(*args,data=None):
    return subprocess.run(['git','-C',str(repo),*args],input=data,capture_output=True,check=True).stdout

assert git('branch','--show-current').decode().strip()=='int_main'
assert not git('diff','--cached','--name-only'), 'Pre-existing staged edits preserved'
assert git('rev-parse','HEAD').decode().strip()=='6010429f718dd8f3757e4e4de1b74f1cbd4a07ac'
paths=[p for p in (repo/task).iterdir() if p.is_file()]
assert all(p.suffix in {'.md','.py','.json','.log'} for p in paths)
for path in paths:
    path.read_bytes().decode('utf-8',errors='strict')
git('add','--',task,'docs/experience-index.md','docs/release-agent-checklist.md')
original=git('show','HEAD:'+log).decode('utf-8')
working=(repo/log).read_text(encoding='utf-8')
owned=[line for line in working.splitlines() if line.startswith('- 2026-12-07 release-pipeline-optimization')]
assert len(owned)==2 and all(line not in original for line in owned)
staged=original.rstrip()+'\n\n'+'\n'.join(owned)+'\n'
blob=git('hash-object','-w','--stdin',data=staged.encode('utf-8')).decode().strip()
git('update-index','--cacheinfo','100644',blob,log)
assert (repo/log).read_text(encoding='utf-8')==working
names=git('diff','--cached','--name-only').decode('utf-8').splitlines()
assert all(n.startswith(task+'/') or n in {log,'docs/experience-index.md','docs/release-agent-checklist.md'} for n in names)
git('diff','--cached','--check')
print('Staged '+str(len(names))+' task-owned files; unrelated working-tree edits preserved')
