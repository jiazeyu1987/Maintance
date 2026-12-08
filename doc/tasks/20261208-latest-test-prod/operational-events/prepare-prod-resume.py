"""Create distinct retry receipts while retaining the original failed preflight."""
import json
from pathlib import Path
task=Path(__file__).resolve().parent
attempt=task.parent/'attempt-35a83ceb'
prod=Path('C:/SpugHandoff/release/private/final-test-prod-20261208/prod')
out=prod/'events-attempt'
out.mkdir(exist_ok=False)
for name in ('scheduler-control.cjs','drain-poll.py'):
    (out/name).write_bytes((prod/name).read_bytes())
path=attempt/'deployment-action.py';s=path.read_text('utf-8')
assert "assert psutil.Process(66224).create_time()==1796635286.079358" in s
s=s.replace("out=base/'prod' if env=='prod' else base","out=base/'prod/events-attempt' if env=='prod' else base")
s=s.replace("request_id='final-1208-'+tag+'-'+mode", "request_id='final-1208-'+tag+'-'+mode+('-events' if env=='prod' else '')")
s=s.replace('assert psutil.Process(66224).create_time()==1796635286.079358',"installation=json.loads((task.parent/'operational-events/installation-result.json').read_text('utf-8'))\nassert installation['status']=='installed'\nassert psutil.Process(installation['newPid']).create_time()==installation['newCreated']")
path.write_text(s,encoding='utf-8')
for name in ('verify-release.py','collect-final-evidence.py'):
    path=attempt/name;s=path.read_text('utf-8');assert "base/'prod'" in s
    s=s.replace("base/'prod'","base/'prod/events-attempt'")
    path.write_text(s,encoding='utf-8')
print('Distinct production retry directory prepared; original failed receipts retained')
