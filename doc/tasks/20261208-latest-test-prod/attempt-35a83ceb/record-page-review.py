"""Persist an explicit per-event agent review bound to actual receipt bytes."""
import hashlib
import json
from pathlib import Path
import sys

task=Path(__file__).resolve().parent;root=Path('C:/SpugHandoff/release')
base=root/'private/final-test-prod-20261208'
env=sys.argv[1];assert env in ('test','prod')
out=base if env=='test' else base/'prod/events-attempt'
pages=out/('pages-test' if env=='test' else 'pages-prod-acceptance')
raw=(pages/'menu-page.private.json').read_bytes();data=json.loads(raw)
pin=json.loads((task/'package-pin.json').read_text('utf-8'))
review=json.loads((task/(env+'-page-review-input.json')).read_text('utf-8'))
assert review['receiptSha256']==hashlib.sha256(raw).hexdigest()
assert data['releaseTag']==pin['releaseTag'] and data['environment']==env
assert len(data['checks'])==9 and all(row['status']=='PASS' for row in data['checks']) and not data.get('error')
events=data['observations'];rows=review['observations']
assert sorted(row['index'] for row in rows)==list(range(len(events)))
assert all(row['classification']=='nonblocking-observation' and row['reason'] and row['followupOwner'] for row in rows)
for row in rows:
    event=events[row['index']]
    digest=hashlib.sha256(json.dumps(event,sort_keys=True,ensure_ascii=False).encode('utf-8')).hexdigest()
    assert row['eventSha256']==digest
    row['kind']=event['kind']
submission=json.loads((out/('publish-test-submission.json' if env=='test' else 'promote-submission.json')).read_text('utf-8'))
report=dict(status='PASS_WITH_OBSERVATIONS' if events else 'PASS',environment=env,releaseTag=pin['releaseTag'],
            packageSha256=pin['packageSha256'],jobId=submission['id'],
            entry='http://172.30.30.58:8081' if env=='test' else 'http://172.30.30.57:38084',
            reviewer='Codex',startedAt=data['startedAt'],endedAt=data['endedAt'],
            scriptSha256=hashlib.sha256((pages/'menu-page-check.cjs').read_bytes()).hexdigest(),
            receiptSha256=review['receiptSha256'],checks=data['checks'],observations=rows,blockers=[],
            scope='Current nine required readonly UI smoke checks only. Business write workflows and unavailable external resources are not accepted by this report.')
(out/(env+'-page-review.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
(task/(env+'-page-review.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(status=report['status'],checks=len(data['checks']),reviewed=len(rows))))
