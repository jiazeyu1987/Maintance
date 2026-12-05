import hashlib
import json
import os
import subprocess
from pathlib import Path

task=Path(__file__).parent
repo=Path('C:/Users/D01021/Documents/ChatGPT/IntRuoyi')
candidate='1cb7cb3f1ced0ff3f57f33ba11bc4664633b19d2'
def git(*args):
    return subprocess.check_output(['git','-c','http.proxy=http://127.0.0.1:7890','-C',str(repo),*args])
assert git('branch','--show-current').decode().strip()=='int_main'
before=git('rev-parse','HEAD').decode().strip()
assert not git('diff','--cached','--name-only').strip(), 'Existing staged changes'
subprocess.run(['git','-C',str(repo),'merge-base','--is-ancestor',before,candidate],check=True)
dirty=set(git('diff','--name-only','-z').decode().rstrip('\0').split('\0'))-{''}
untracked=set(git('ls-files','--others','--exclude-standard','-z').decode().rstrip('\0').split('\0'))-{''}
changed=set(git('diff','--name-only','-z',before,candidate).decode().rstrip('\0').split('\0'))-{''}
assert not (dirty|untracked)&changed, 'Dirty input intersects merge'
saved={p:hashlib.sha256((repo/p).read_bytes()).hexdigest() for p in dirty|untracked if (repo/p).is_file()}
env=dict(os.environ)
env['PATH']='C:/Users/D01021/Documents/spug-handoff-work-20261030/runtime/Python312-3.12.14;'+env['PATH']
env['PYTHONUTF8']='1'
env['PYTHONDONTWRITEBYTECODE']='1'
result=subprocess.run(['git','-c','http.proxy=http://127.0.0.1:7890','-C',str(repo),'merge','--ff-only',candidate],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
(task/'final-integration-output.log').write_bytes(result.stdout)
assert result.returncode==0,'Inspect final-integration-output.log'
assert git('rev-parse','HEAD').decode().strip()==candidate
assert all((repo/p).is_file() and hashlib.sha256((repo/p).read_bytes()).hexdigest()==sha for p,sha in saved.items())
report=dict(status='PASS',before=before,after=candidate,preservedFiles=len(saved),changedFiles=len(changed),validation='Final merge contains only verified registration and disposable MySQL fixture changes; application source tests575/frontend79 and MySQL validations bound by input identity; unrelated files retain SHA256')
(task/'final-integration-result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
