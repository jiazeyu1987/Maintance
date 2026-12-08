import json,subprocess,sys,re
from pathlib import Path
task=Path(__file__).resolve().parent;root=Path('C:/SpugHandoff/release');repo=task.parents[3]
install=root/'mt-events-install-1208';main=root/'mt-operational-events-1208'
prefix='ops/spug/release-center/'
files=[prefix+'intruoyi_executor.py',prefix+'test_registered_technical_resolution.py']
def git(p,*args):return subprocess.check_output(['git','-C',str(p),*args])
modules=json.loads((task/'install-regression.json').read_text('utf-8'))['modules']+['test_registered_technical_resolution']
reports={}
for mode,p in [('install',install),('main',main)]:
    if mode=='main':
        assert not git(p,'status','--porcelain').strip()
        git(p,'merge','--no-edit',reports['install']['commit'])
    run=subprocess.run([sys.executable,'-X','utf8','-B','-m','unittest',*modules],cwd=p/prefix,capture_output=True,timeout=180)
    raw=run.stdout+run.stderr
    (root/f'private/final-test-prod-20261208/prod/registration-{mode}-regression.log').write_bytes(raw)
    assert run.returncode==0 and b'Ran 186 tests' in raw and b'skipped=' not in raw,raw.decode('utf-8',errors='replace')
    if mode=='install':
        status=git(p,'status','--porcelain','--untracked-files=all').decode().splitlines()
        assert {line[3:] for line in status}==set(files)
        git(p,'add','--',*files)
        git(p,'commit','-m','修复: 登记起点核验既有技术复核关联')
    commit=git(p,'rev-parse','HEAD').decode().strip()
    reports[mode]=dict(status='PASS',tests=186,skipped=False,commit=commit,modules=modules)
    (task/f'registration-{mode}-regression.json').write_text(json.dumps(reports[mode],indent=2),encoding='utf-8')
    assert not git(p,'status','--porcelain').strip()
assert json.loads((task/'historical-link-result.json').read_text('utf-8'))['status']=='PASS'
s=(task/'integrate.py').read_text('utf-8')
s=s.replace("target='f72ca86468cf490053f69dfba70efad5a66f791a';base='f064d37bd3a7ef94ab9ccac88934b2207db15b33'",f"target='{reports['main']['commit']}';base='f72ca86468cf490053f69dfba70efad5a66f791a'")
s=s.replace("(mode+'-regression.json')","('registration-'+mode+'-regression.json')").replace("report['tests']==184","report['tests']==186")
s=s.replace("assert not git('diff','a28d1cf8',target).strip()", "assert git('merge-base','--is-ancestor',"+repr(reports['install']['commit'])+",target)==b''")
s=s.replace('len(changed)==9','len(changed)==2').replace('maintenance-before-events-merge','maintenance-before-registration-merge').replace('maintenance-events-merge','maintenance-registration-merge').replace("'integration-result.json'","'registration-integration-result.json'")
(task/'integrate-registration.py').write_text(s,encoding='utf-8')
print(json.dumps(reports))
