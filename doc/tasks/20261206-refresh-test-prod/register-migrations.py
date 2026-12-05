"""Reproduce missing registration and add only the two reviewed forward migrations."""
import subprocess,json,hashlib
from pathlib import Path
app=Path('C:/SpugHandoff/release/app-refresh-1206')
task=Path(__file__).parent
out=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261206')
assert subprocess.check_output(['git','-C',str(app),'rev-parse','HEAD']).decode().strip()=='18443d7804613295c2413602f5950243103df73b'
assert not subprocess.check_output(['git','-C',str(app),'status','--porcelain']).strip()
import sys
cmd=[sys.executable,'-X','utf8','-B','-m','unittest','scripts.preflight.test_release_source_registration']
red=subprocess.run(cmd,cwd=app,capture_output=True)
(out/'registration-red.log').write_bytes(red.stdout+red.stderr)
assert red.returncode!=0 and b'New SQL must be explicitly reviewed for release' in red.stderr
names=['20261205_mes_pqc_aggregate_active_order_lock_index.sql','20261205_system_esign_full_idempotency_index.sql']
assert all(name.encode() in red.stderr for name in names)
path=app/'IntRuoyiBackend/sql/mysql/release-sources.json'
raw=path.read_bytes();text=raw.decode('utf8');catalog=json.loads(text)
assert all(n not in catalog['migrations'] for n in names)
needle='    "20261204_mes_pqc_inspection_groups.sql"'
assert text.count(needle)==1
newline='\r\n' if b'\r\n' in raw else '\n'
replacement=needle+','+newline+'    "'+names[0]+'",'+newline+'    "'+names[1]+'"'
text=text.replace(needle,replacement)
assert json.loads(text)['migrations']==catalog['migrations']+names
path.write_bytes(text.encode('utf8'))
green=subprocess.run(cmd,cwd=app,capture_output=True)
(out/'registration-green.log').write_bytes(green.stdout+green.stderr)
assert green.returncode==0
result=dict(status='PASS',redExitCode=red.returncode,greenExitCode=green.returncode,added=names,sourceCommit='18443d7804613295c2413602f5950243103df73b',fileSha256=hashlib.sha256(path.read_bytes()).hexdigest())
(task/'registration-result.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(result))
