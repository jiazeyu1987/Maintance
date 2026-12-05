"""Commit only this completed task and its own appended shared-log segment."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
repo=Path('C:/Users/D01021/Documents/ChatGPT/Maintance')
task=Path(__file__).resolve().parent
rel='doc/tasks/20261204-refresh-test-prod'
def git(*args,input=None):
 return subprocess.run(['git','-C',str(repo),*args],input=input,capture_output=True,check=True).stdout
proof=json.loads((task/'final-release-proof.json').read_text('utf8'));assert proof['status']=='PASS'
assert '## Current Status\ncompleted' in (task.parent/'task.md').read_text('utf8')
assert not git('diff','--cached','--name-only').strip(),'Unrelated staged files must be preserved'
subprocess.run([sys.executable,'-X','utf8','-B',str(task/'audit-task-records.py')],check=True)
log=repo/'docs/request-command-log.md';before=log.read_bytes()
head=git('show','HEAD:docs/request-command-log.md').decode('utf8')
current=before.decode('utf8').replace('\r\n','\n')
marker='- 2026-12-04 refresh-test-prod: user goal latest IntRuoyi -> test58 -> same package prod57.'
assert current.count(marker)==1 and marker not in head
segment=(task.parent/'request-command-log.md').read_text('utf8')
assert segment.startswith(marker)
assert all(block in current for block in segment.strip().split('\n\n')),'Owned log paragraphs must match actual shared log'
assert segment.rstrip().endswith('无凭据输出。'),'Final unique closeout log tail required'
staged=head.rstrip()+'\n\n'+segment
git('add','--',rel)
blob=git('hash-object','-w','--stdin',input=staged.encode('utf8')).decode().strip()
git('update-index','--cacheinfo','100644,'+blob+',docs/request-command-log.md')
names=git('diff','--cached','--name-only').decode('utf8').splitlines()
assert names and all(n.startswith(rel+'/') or n=='docs/request-command-log.md' for n in names)
git('diff','--cached','--check')
env=dict(os.environ);env['PATH']=str(Path(sys.executable).parent)+';'+env['PATH'];env['PYTHONUTF8']='1';env['PYTHONDONTWRITEBYTECODE']='1'
result=subprocess.run(['git','-C',str(repo),'commit','-m','发布: 完成最新代码测试与正式同包晋级'],env=env,capture_output=True)
private=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261204/final-d7a029af8')
(private/'final-record-commit-output.log').write_bytes(result.stdout+result.stderr)
assert result.returncode==0,'Commit failed; inspect private hook output before retry'
assert log.read_bytes()==before,'Shared working log changed'
commit=git('rev-parse','HEAD').decode().strip()
receipt=dict(status='PASS',commit=commit,files=len(names),sharedWorkingLogUnchanged=True,sharedWorkingLogSha256=hashlib.sha256(before).hexdigest())
(private/'final-record-commit.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
print(json.dumps(receipt))
