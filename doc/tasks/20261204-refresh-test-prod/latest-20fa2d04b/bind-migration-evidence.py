"""Reuse the executed migration check only when both exact inputs are unchanged."""
import hashlib
import json
import subprocess
from pathlib import Path
task=Path(__file__).parent
app=Path('C:/SpugHandoff/release/app-refresh-1205')
old='aa59d211c5ae27f55cf4623a14f0510a24b35afe'
new='20fa2d04b75a66c4a6343313032a1438552a13d2'
receipt=json.loads((task.parent/'mysql-migration-pass.json').read_text(encoding='utf-8'))
assert receipt['commit']==old and receipt['exitCode']==0
pins={}
for path in ['IntRuoyiBackend/sql/mysql/20261204_mes_pqc_inspection_groups.sql','scripts/tests/pqc_inspection_groups_mysql_check.py']:
    before=subprocess.check_output(['git','-C',str(app),'show',old+':'+path])
    after=subprocess.check_output(['git','-C',str(app),'show',new+':'+path])
    assert before==after, 'Migration or executable test changed: '+path
    pins[path]=hashlib.sha256(after).hexdigest()
receipt.update(commit=new,executedCommit=old,identityVerified=pins,reuseReason='Latest candidate changes application behavior; migration and its standalone executable test bytes are independently unchanged. Reuses only original executed migration test, not application acceptance.')
(task/'mysql-migration-pass.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
print(json.dumps(receipt))
