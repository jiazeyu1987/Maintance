import hashlib,json,subprocess
from datetime import datetime,timezone
from pathlib import Path
import psutil
task=Path(__file__).resolve().parent
root=Path('C:/SpugHandoff/release')
private=root/'private/update-test-20261203'
app=Path('C:/Users/D01021/Documents/ChatGPT/IntRuoyi')
maintenance=Path('C:/Users/D01021/Documents/ChatGPT/Maintance')
binding=json.loads((task/'release-binding.json').read_text(encoding='utf-8'))
tag=binding['releaseTag']
commit=binding['commit']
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
contracts=read('deployment-contracts.json')
phases=['after-migrations','before-backend-open','before-public-open']
for phase in phases:
    proofs=[c['proof'] for c in contracts['contracts'] if c['proof'].get('phase')==phase]
    assert len(proofs)==1
    proof=proofs[0]
    assert proof['status']=='PASS' and proof['scope']=='all' and len(set(proof['checks']))==10
    assert proof['releaseTag']==tag and proof['manifestSha256']==canonical
assert contracts['markers']['recovery-record.private.json'] and contracts['markers']['business-opened.private.json']
# The pending file is retained history; runtimeOpeningPending from the current
# observer must be false and a bound business-opened proof must exist.
assert any(x['name'].endswith('.sql.gz') and x['bytes']>0 for x in contracts['artifacts'])
page=read('pages-test/menu-page.review.json')
assert page['status'] in ('PASS','PASS_WITH_OBSERVATIONS') and page['releaseTag']==tag
assert len(page['checks'])==9 and all(x['status']=='PASS' for x in page['checks']) and not page['blockers']
assert hashlib.sha256(Path(page['rawEvidence']).read_bytes()).hexdigest()==page['rawSha256']
scheduler=read('scheduler-test-audit-20261203.private.json')
expected={j['id'] for j in scheduler['originalJobs'] if j['status']==1}
assert expected==set(scheduler['changed'])==set(scheduler['restored']) and not scheduler.get('intent')
restore=read('scheduler-test-restore.review.json')
assert restore['releaseTag']==tag and restore['status'] in ('PASS','PASS_WITH_OBSERVATIONS')
cleanup=[]
for label,repo,sha in [('application',app,commit),('maintenance',maintenance,'d5f834fc4b4c1a0f34fd1b8f4dbe070a805a40ea')]:
    proof=read('cleanup-'+label+'.json')
    assert proof['status']=='passed' and proof['ownershipVerified'] and proof['commit']==sha
    registration=subprocess.check_output(['git','-C',str(repo),'worktree','list','--porcelain'],encoding='utf-8')
    assert not Path(proof['path']).exists() and str(Path(proof['path'])).replace('\\','/') not in registration.replace('\\','/')
    cleanup.append(proof)
appregistrations=subprocess.check_output(['git','-C',str(app),'worktree','list','--porcelain'],encoding='utf-8')
assert not (root/'build'/tag).exists() and str(root/'build'/tag).replace('\\','/') not in appregistrations.replace('\\','/')
subprocess.run(['git','-C',str(app),'merge-base','--is-ancestor',commit,'int_main'],check=True)
common=subprocess.check_output(['git','-C',str(app),'rev-parse','--path-format=absolute','--git-common-dir'],encoding='utf-8').strip()
registry=json.loads((Path(common)/'intrruoyi-runtime/worktree-ports.json').read_text(encoding='utf-8'))
slot=[r for r in registry['worktrees'] if r['name']=='app-test-1203']
assert len(slot)==1 and slot[0]['slot']==10 and slot[0]['active'] is False
executor=psutil.Process(68024)
assert executor.create_time()==1796215283.485823
assert Path(executor.cwd()).resolve()==(root/'source/ops/spug/release-center').resolve()
report=dict(status='PASS',observedAt=datetime.now(timezone.utc).isoformat(),environment='test',host='172.30.30.58',runtime=runtime,operationId=remote['operationId'],databaseContractPhases=phases,pageChecks=9,reviewedObservations=len(page['observations']),pageStatus=page['status'],schedulerRestored=sorted(expected),cleanup=cleanup,slotReleased=10,executorUnchanged=True,producedSourceCommit=commit,mergedInto='int_main',limitations=page['scope'])
(task/'release-result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(status='PASS',releaseTag=tag,source=commit,cleanupCount=len(cleanup),slotReleased=10)))
