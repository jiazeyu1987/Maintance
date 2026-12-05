"""Check this task's records before selective final staging; never print secrets."""
import hashlib,json,re,subprocess
from pathlib import Path
task=Path(__file__).resolve().parent.parent
protected=Path('C:/SpugHandoff/release')
secrets=set()
def collect(value,key=''):
 if isinstance(value,dict):
  for k,v in value.items():collect(v,k)
 elif isinstance(value,list):
  for item in value:collect(item,key)
 elif isinstance(value,str) and len(value)>=6 and re.search(r'password|token|secret|bridgekey|privatekey',key,re.I):
  secrets.add(value)
for path in [protected/'executor.private.json',protected/'private/loginCredentials.json']:
 collect(json.loads(path.read_text('utf-8-sig')))
files=[];issues=[]
for path in sorted(task.rglob('*')):
 if not path.is_file():continue
 rel=path.relative_to(task).as_posix()
 if path.name.endswith('.private.json') or path.suffix in ('.png','.zip','.gz','.pyc'):
  issues.append(dict(file=rel,reason='private or generated artifact'));continue
 raw=path.read_bytes()
 try:text=raw.decode('utf-8-sig')
 except UnicodeDecodeError:issues.append(dict(file=rel,reason='non-UTF8'));continue
 if any(secret in text for secret in secrets):issues.append(dict(file=rel,reason='protected credential value detected'))
 if len(raw)>1000000:issues.append(dict(file=rel,reason='oversized raw artifact'))
 files.append(dict(path=rel,size=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
result=dict(status='PASS' if not issues else 'BLOCKED',fileCount=len(files),issues=issues,files=files)
out=protected/'private/refresh-test-prod-20261204/final-d7a029af8/task-records-audit.private.json'
out.write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(dict(status=result['status'],fileCount=len(files),issues=issues)))
assert not issues,'Task records require review before staging'
