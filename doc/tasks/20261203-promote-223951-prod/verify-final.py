import hashlib,json
from pathlib import Path
root=Path('C:/SpugHandoff/release/private/promote-223951-20261203')
def read(n):return json.loads((root/n).read_bytes())
runtime=read('prod-final-runtime-verification.json')
assert runtime['status']=='PASS' and runtime['operation']=='SUCCESS'
o=read('observe.json');assert o['backupSourceBindingPending'] is False and o['runtimeOpeningPending'] is False
assert o['readOnly']==dict(read_only=False,super_read_only=False)
deploy=read('prod-deploy-progress.json');opened=read('prod-open-progress.json')
for v in (deploy,opened):
 assert v['operations'] and all(x['status']=='succeeded' and x['worker']=='stopped' for x in v['operations'])
contracts=deploy['databaseContractReceipts']+opened['databaseContractReceipts']
for phase in ('after-migrations','before-backend-open','before-public-open'):
 matches=[c for c in contracts if c['phase']==phase];assert matches,phase
 for c in matches:
  assert c['scope']=='all' and len(c['checks'])==10 and c['status']=='PASS'
  assert c['releaseTag']=='2026-12-02-22-39-51'
  assert c['manifestSha256']=='70ef4eb15aa35fd5e7a69222e6bfc6b680d5397c4e730045e0a9d1c64c898369'
  assert c['catalogSha256']=='773f6f879e64493d5ee137866bfdf65214a5acb6877a96c9b60863d6a2bab406'
for stage in ('pages-prod-maintenance','pages-prod'):
 for name in ('menu-page','print-page'):
  review=read(stage+'/'+name+'.review.json');raw=root/stage/(name+'.private.json')
  assert review['status']=='PASS_WITH_OBSERVATIONS' and review['rawSha256']==hashlib.sha256(raw.read_bytes()).hexdigest()
receipt=read('scheduler-prod-promote-20261203.private.json')
expected={5624,5623,5621,5620,5610,5609,5601}
assert set(receipt['changed'])==set(receipt['restored'])==expected
assert read('scheduler-prod-restore.review.json')['status']=='PASS_WITH_OBSERVATIONS'
report=dict(status='PASS',releaseTag=runtime['releaseTag'],sourceCommit=runtime['gitCommit'],runtime=runtime,databasePhases=['after-migrations','before-backend-open','before-public-open'],fullContractCount=10,schedulerRestored=sorted(expected),backupSourceBindingPending=False,runtimeOpeningPending=False,recoveryPolicy='Previously authorized external recovery; not newly verified external backup',scope='Readonly page acceptance and print authentication; no physical printing or business writes')
(root/'final-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
