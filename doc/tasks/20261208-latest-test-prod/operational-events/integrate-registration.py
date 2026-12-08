import hashlib,json,subprocess
from pathlib import Path
task=Path(__file__).parent;repo=task.resolve().parents[3]
target='e4f5acd765b21a67d43210f747176ef4e8d9a370';base='f72ca86468cf490053f69dfba70efad5a66f791a'
def git(*args):return subprocess.check_output(['git','-c','http.proxy=http://127.0.0.1:7890','-C',str(repo),*args])
def snapshot():
 status=git('status','--porcelain=v1','-z','--untracked-files=all');files={}
 for row in status.decode('utf-8').split('\0'):
  if not row:continue
  assert row[:2].strip() not in ('R','C')
  p=repo/row[3:]
  files[row[3:]]=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
 return dict(statusSha=hashlib.sha256(status).hexdigest(),files=files,
             stagedSha=hashlib.sha256(git('diff','--cached','--binary')).hexdigest())
assert git('rev-parse','HEAD').decode().strip()==base
assert git('branch','--show-current').strip()==b'int_main'
for mode in ('main','install'):
 report=json.loads((task/('registration-'+mode+'-regression.json')).read_text('utf-8'))
 assert report['status']=='PASS' and report['tests']==186 and not report['skipped']
assert git('merge-base','--is-ancestor','af5664b9743a73efe09e0342db68b3e3ff0587ac',target)==b''
before=snapshot();changed=git('diff','--name-only',base,target).decode().splitlines()
assert len(changed)==2 and not set(changed)&set(before['files']),'Incoming implementation overlaps existing edits'
private=Path('C:/SpugHandoff/release/private/final-test-prod-20261208/prod')
(private/'maintenance-before-registration-merge.json').write_text(json.dumps(before),encoding='utf-8')
run=subprocess.run(['git','-C',str(repo),'merge','--ff-only',target],capture_output=True)
(private/'maintenance-registration-merge.log').write_bytes(run.stdout+run.stderr)
assert run.returncode==0,'Maintenance integration failed'
assert snapshot()==before,'Unrelated edits changed during integration; retain evidence'
assert git('rev-parse','HEAD').decode().strip()==target
result=dict(status='PASS',commit=target,preservedDirtyFiles=len(before['files']),files=changed)
(task/'registration-integration-result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
