"""Export scoped nonsecret final receipts only after both environments pass."""
import hashlib,json,sys
from pathlib import Path
from datetime import datetime,timezone
root=Path('C:/SpugHandoff/release');task=Path(__file__).resolve().parent
base=root/'private/final-test-prod-20261208'
pin=json.loads((task/'package-pin.json').read_text('utf8'))
sys.path.insert(0,str(root/'source/ops/spug/release-center'))
from state_store import read_state
state=read_state(root/'state/state.sqlite3')
package=next(p for p in state['packages'] if p['releaseTag']==pin['releaseTag'])
assert package['stage']=='prod-accepted'
reports=[]
for env,folder in [('test',base),('prod',base/'prod/events-attempt')]:
    runtime=json.loads((folder/f'{env}-final-runtime-verification.json').read_text('utf8'))
    contract=json.loads((folder/'database-contract-summary.json').read_text('utf8'))
    review=json.loads((folder/f'{env}-page-review.json').read_text('utf8'))
    assert runtime['status']==contract['status']=='PASS'
    assert runtime['releaseTag']==contract['releaseTag']==review['releaseTag']==pin['releaseTag']
    assert runtime['packageSha256']==contract['packageSha256']==review['packageSha256']==pin['packageSha256']
    assert review['status'] in ('PASS','PASS_WITH_OBSERVATIONS') and not review['blockers']
    scheduler=json.loads((folder/f'scheduler-{env}-audit-20261208.private.json').read_text('utf8'))
    original={j['id'] for j in scheduler['originalJobs'] if j['status']==1}
    assert original==set(scheduler['changed'])==set(scheduler['restored']) and not scheduler.get('intent')
    assert scheduler['releaseTag']==pin['releaseTag'] and scheduler['environment']==env
    raw=(folder/f'scheduler-control-startupfix-{env}-restore.private.json').read_bytes()
    restored=json.loads(raw)
    assert not restored.get('error') and all(c['status']=='PASS' for c in restored['checks'])
    reports.append(dict(environment=env,runtime=runtime,databaseContract=contract,
                        pageReviewStatus=review['status'],pageChecks=len(review['checks']),
                        scheduler=dict(status='PASS',originalEnabledIds=sorted(original),
                                       restoredIds=sorted(scheduler['restored']),receiptSha256=hashlib.sha256(raw).hexdigest())))
result=dict(status='PASS',observedAt=datetime.now(timezone.utc).isoformat(),releaseTag=pin['releaseTag'],
            gitCommit=pin['gitCommit'],packageSha256=pin['packageSha256'],stage=package['stage'],environments=reports,
            scope='Test and production only; no audit/backup server deployment. UI smoke excludes business writes.')
(task/'final-release-evidence.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(dict(status=result['status'],stage=result['stage'],environments=len(reports))))
