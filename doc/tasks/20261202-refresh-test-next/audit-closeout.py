"""Check actual release evidence and owned resource cleanup before completion."""
import hashlib,json,subprocess
from datetime import datetime,timezone
from pathlib import Path
import psutil

task=Path(__file__).resolve().parent
root=Path('C:/SpugHandoff/release')
private=root/'private/refresh-test-20261202'
repo=Path('C:/Users/D01021/Documents/ChatGPT/IntRuoyi')
tag='2026-12-02-22-39-51'
commit='82e01988789eadbbcf567637fcbb77ee17246f81'
def read(name):
    return json.loads((private/name).read_text(encoding='utf-8'))
runtime=read('test-final-runtime-verification.json')
assert runtime['status']=='PASS' and runtime['gitCommit']==commit and runtime['releaseTag']==tag
assert runtime['IMAGE_TAG']==tag and runtime['backendHealth']=='UP' and runtime['frontendHttpStatus']==200
observe=read('test-observe.json')
assert observe['releaseTag']==tag and not any(observe.get(k) for k in ('maintenance','runtimeOpeningPending','backupSourceBindingPending'))
remote=read('remote-deployment.json')
assert remote['status']=='succeeded' and remote['jobId']==runtime['jobId']
manifest=json.loads((root/'state/packages'/tag/'manifest.json').read_text(encoding='utf-8'))
canonical=hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()).hexdigest()
contracts=read('deployment-contracts.json')['contracts']
phases=['after-migrations','before-backend-open','before-public-open']
for phase in phases:
    proofs=[c['proof'] for c in contracts if c['proof'].get('phase')==phase]
    assert len(proofs)==1
    proof=proofs[0]
    assert proof['status']=='PASS' and proof['scope']=='all' and len(set(proof['checks']))==10
    assert proof['releaseTag']==tag and proof['manifestSha256']==canonical
    assert proof['catalogSha256']=='773f6f879e64493d5ee137866bfdf65214a5acb6877a96c9b60863d6a2bab406'
page=read('pages-test/menu-page.review.json')
assert page['status']=='PASS_WITH_OBSERVATIONS' and page['releaseTag']==tag
assert len(page['checks'])==9 and all(x['status']=='PASS' for x in page['checks'])
assert len(page['observations'])==10 and not page['blockers']
assert hashlib.sha256(Path(page['rawEvidence']).read_bytes()).hexdigest()==page['rawSha256']
scheduler=read('scheduler-test-audit-20261202.private.json')
expected={j['id'] for j in scheduler['originalJobs'] if j['status']==1}
assert len(expected)==8 and expected==set(scheduler['changed'])==set(scheduler['restored']) and not scheduler.get('intent')
assert read('docker-probe-cleanup.json')['status']=='PASS'
registrations=subprocess.check_output(['git','-C',str(repo),'worktree','list','--porcelain'],encoding='utf-8')
cleanup=[]
for name in ('failed-build','precheck'):
    proof=read('cleanup-'+name+'.json')
    assert proof['status']=='passed' and proof['ownershipVerified'] and proof['commit']==commit
    assert not Path(proof['path']).exists() and str(Path(proof['path'])).replace('\\','/') not in registrations.replace('\\','/')
    cleanup.append(proof)
assert not (root/'build'/tag).exists() and str(root/'build'/tag) not in registrations.replace('\\','/')
common=subprocess.check_output(['git','-C',str(repo),'rev-parse','--path-format=absolute','--git-common-dir'],encoding='utf-8').strip()
registry=json.loads((Path(common)/'intrruoyi-runtime/worktree-ports.json').read_text(encoding='utf-8'))
slot=[r for r in registry['worktrees'] if r['name']=='refresh-test-20261202']
assert len(slot)==1 and slot[0]['slot']==10 and slot[0]['active'] is False
executor=psutil.Process(68024)
assert abs(executor.create_time()-1796215283.485823)<1
assert Path(executor.cwd()).resolve()==(root/'source/ops/spug/release-center').resolve()
report=dict(status='PASS',observedAt=datetime.now(timezone.utc).isoformat(),environment='test',host='172.30.30.58',runtime=runtime,operationId=remote['operationId'],databaseContractPhases=phases,pageChecks=9,reviewedObservations=10,pageStatus=page['status'],schedulerRestored=sorted(expected),cleanup=cleanup,slotReleased=10,executorUnchanged=True,producedSourceCommits=False,limitations=page['scope'])
(task/'release-result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(status='PASS',releaseTag=tag,source=commit,cleanupCount=len(cleanup),slotReleased=10)))
