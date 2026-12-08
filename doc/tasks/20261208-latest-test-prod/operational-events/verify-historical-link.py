import json,sys
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).parent
sys.path.insert(0,str(root/'mt-events-install-1208/ops/spug/release-center'))
from state_store import read_state
from intruoyi_executor import IntRuoyiExecutor
e=IntRuoyiExecutor.__new__(IntRuoyiExecutor);e.state=read_state(root/'state/state.sqlite3')
f=next(j for j in e.state['jobs'] if j['id']=='JOB-78497d264b')
proof=e.registered_technical_resolution(f)
assert proof is not None,'Historical technical reconciliation did not satisfy the strict contract'
result=dict(status='PASS',mutations=False,proof=proof)
(task/'historical-link-result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
