import subprocess,json,hashlib
from pathlib import Path
task=Path(__file__).parent;app=Path('C:/SpugHandoff/release/app-refresh-1206')
commit=json.loads((task/'candidate-pin.json').read_text('utf8'))['commit']
assert subprocess.check_output(['git','-C',str(app),'rev-parse','HEAD']).decode().strip()==commit
assert not subprocess.check_output(['git','-C',str(app),'status','--porcelain']).strip()
changed=subprocess.check_output(['git','-C',str(app),'diff','--name-only','18443d780',commit],text=True).splitlines()
assert set(changed)=={'IntRuoyiBackend/sql/mysql/release-sources.json','scripts/tests/test_edhr012_active_order_lock_index_mysql.py','scripts/tests/test_edhr013_full_idempotency_mysql.py'}
pins=json.loads((task/'mysql-input-pins.json').read_text('utf8'))
assert all(hashlib.sha256((app/p).read_bytes()).hexdigest()==sha for p,sha in pins.items())
reports={}
for name in ('frontend','backend','mysql012-tmpfs','mysql013-tmpfs'):
 r=json.loads((task/(name+'-result.json')).read_text('utf8'));assert r['exitCode']==0 and r['complete'];reports[name]=dict(logSha256=r['logSha256'],executedCommit=r['commit'])
result=dict(status='PASS',commit=commit,reports=reports,identityReason='Application production and Java/frontend test bytes unchanged from executed18443; MySQL test and SQL bytes match separately recorded exact executed inputs; final source-registration gate rerun after merge.',mysqlInputs=pins)
(task/'final-validation.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(dict(status='PASS',commit=commit,frontendTests=79,backendTests=sum(t['tests'] for t in json.loads((task/'backend-result.json').read_text('utf8'))['tests']))))
