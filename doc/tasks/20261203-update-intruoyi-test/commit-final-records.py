import json,os,re,subprocess
from pathlib import Path
task=Path(__file__).resolve().parent
repo=task.parents[2]
root=Path('C:/SpugHandoff/release')
assert '\ncompleted\n' in (task/'task.md').read_text(encoding='utf-8')
assert json.loads((task/'release-result.json').read_text(encoding='utf-8'))['status']=='PASS'
def git(*args,data=None,env=None):
    return subprocess.check_output(['git','-C',str(repo),*args],input=data,env=env)
assert git('branch','--show-current').decode().strip()=='int_main'
staged=set(git('diff','--cached','--name-only').decode().splitlines())
before=git('rev-parse','HEAD').decode().strip()
relative=task.relative_to(repo).as_posix()+'/'
excluded={'integration-output.log','test_release_source_registration.log','final-records-commit.json'}
files={relative+p.name:p.read_bytes() for p in task.iterdir() if p.is_file() and p.name not in excluded}
assert not staged or staged==set(files)|{'docs/request-command-log.md'},'Unrelated staged edits preserved'
for name,data in files.items():
    value=data.decode('utf-8').replace('\r\n','\n')
    files[name]=value.encode('utf-8')
    (repo/name).write_bytes(files[name])
assert all(Path(name).suffix in ('.py','.ps1','.md','.json') for name in files)
credentials=[json.loads((root/'executor.private.json').read_text(encoding='utf-8')),json.loads((root/'private/loginCredentials.json').read_text(encoding='utf-8-sig'))]
secret_values=[]
def collect(value):
    if isinstance(value,dict):
        for key,item in value.items():
            if re.search(r'password|token|secret|bridgeKey',key,re.I) and isinstance(item,str) and len(item)>=6:
                secret_values.append(item)
            collect(item)
    elif isinstance(value,list):
        for item in value:collect(item)
for value in credentials:collect(value)
logpath='docs/request-command-log.md'
working=(repo/logpath).read_bytes()
headlog=git('show',before+':'+logpath).decode('utf-8')
initial='## 2026-12-03 更新IntRuoyi并发布测试服（20261203-update-intruoyi-test）'
workingtext=working.decode('utf-8').replace('\r\n','\n')
start=workingtext.index(initial)
end=workingtext.find('\n## ',start+len(initial))
initialentry=workingtext[start:end if end>=0 else len(workingtext)].rstrip()
fragment=(task/'request-log-entry.md').read_text(encoding='utf-8')
assert initial not in headlog and '## 2026-12-03 update-intruoyi-test 发布收尾' not in headlog
files[logpath]=(headlog.rstrip()+'\n\n'+initialentry+'\n'+fragment).encode('utf-8')
for name,data in files.items():
    value=data.decode('utf-8')
    assert '\ufffd' not in value,'Encoding replacement found: '+name
    assert not any(secret in value for secret in secret_values),'Credential content rejected: '+name
    assert not re.search(r'-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----',value),'Private key rejected'
for name,data in files.items():
    blob=git('hash-object','-w','--stdin',data=data).decode().strip()
    git('update-index','--add','--cacheinfo','100644,'+blob+','+name)
assert set(git('diff','--cached','--name-only').decode().splitlines())==set(files)
git('diff','--cached','--check')
env=dict(os.environ)
env['PATH']='C:/Users/D01021/Documents/spug-handoff-work-20261030/runtime/Python312-3.12.14;'+env['PATH']
env['PYTHONUTF8']='1'
env['PYTHONDONTWRITEBYTECODE']='1'
git('commit','-m','任务: 记录最新IntRuoyi测试发布与收尾',env=env)
commit=git('rev-parse','HEAD').decode().strip()
assert set(git('diff-tree','--no-commit-id','--name-only','-r',commit).decode().splitlines())==set(files)
assert (repo/logpath).read_bytes()==working,'Working request log changed'
for name,data in files.items():assert git('show',commit+':'+name)==data
report=dict(status='PASS',commit=commit,parent=before,files=len(files),branch='int_main',pushed=False,unrelatedWorkingRequestLogPreserved=True)
(task/'final-records-commit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
