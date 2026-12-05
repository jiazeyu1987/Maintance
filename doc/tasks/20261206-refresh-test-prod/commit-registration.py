"""Commit the scoped source repair only after all required verification passes."""
import json,subprocess,os,sys,hashlib
from pathlib import Path
task=Path(__file__).parent;app=Path('C:/SpugHandoff/release/app-refresh-1206')
out=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261206')
def git(*args):return subprocess.check_output(['git','-C',str(app),*args])
assert git('branch','--show-current').decode().strip()=='codex/release-1206-migration-registration'
for name in ('mysql012-tmpfs','mysql013-tmpfs','backend','frontend'):
    value=json.loads((task/(name+'-result.json')).read_text('utf8'))
    assert value['exitCode']==0 and value['complete'],name
assert json.loads((task/'registration-result.json').read_text('utf8'))['status']=='PASS'
files=['IntRuoyiBackend/sql/mysql/release-sources.json','scripts/tests/test_edhr012_active_order_lock_index_mysql.py','scripts/tests/test_edhr013_full_idempotency_mysql.py']
assert set(git('diff','--name-only').decode().splitlines())==set(files)
assert not git('diff','--cached','--name-only').strip()
run=subprocess.run([sys.executable,'-X','utf8','-B','-m','unittest','scripts.preflight.test_release_source_registration'],cwd=app,capture_output=True)
(out/'registration-final.log').write_bytes(run.stdout+run.stderr);assert run.returncode==0
pins={p:hashlib.sha256((app/p).read_bytes()).hexdigest() for p in files}
git('diff','--check');git('add','--',*files)
assert set(git('diff','--cached','--name-only').decode().splitlines())==set(files)
env=dict(os.environ);env['PATH']=str(Path(sys.executable).parent)+';'+env['PATH'];env['PYTHONUTF8']='1';env['PYTHONDONTWRITEBYTECODE']='1'
run=subprocess.run(['git','-C',str(app),'commit','-m','发布: 登记索引迁移并隔离测试临时存储'],env=env,capture_output=True)
(out/'source-commit.log').write_bytes(run.stdout+run.stderr);assert run.returncode==0
commit=git('rev-parse','HEAD').decode().strip()
assert all(hashlib.sha256((app/p).read_bytes()).hexdigest()==sha for p,sha in pins.items())
(task/'candidate-pin.json').write_text(json.dumps(dict(commit=commit,parent='18443d7804613295c2413602f5950243103df73b',files=pins,status='committed_pending_integration'),indent=2),encoding='utf8')
print(json.dumps(dict(status='PASS',commit=commit,files=files)))
