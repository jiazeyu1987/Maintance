"""Collect scoped release proof only after both environments and cleanup pass."""
import hashlib,json,sqlite3,psutil,subprocess
from pathlib import Path
root=Path('C:/SpugHandoff/release');task=Path(__file__).parent
base=root/'private/refresh-test-prod-20261204/final-d7a029af8'
tag='2026-12-05-02-19-52';commit='d7a029af8f0f920c486e783ae964cbdc31a736d5'
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
 state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
pkg=next(p for p in state['packages'] if p['releaseTag']==tag)
assert pkg['gitCommit']==commit
evidence={};jobs=[]
build_id=json.loads((base/'build-submission.json').read_text('utf8'))['id']
recovery_id=json.loads((base/'resume-sealed-submission.json').read_text('utf8'))['id']
build=next(j for j in state['jobs'] if j['id']==build_id)
recovery=next(j for j in state['jobs'] if j['id']==recovery_id)
assert recovery['status']=='succeeded' and recovery['originalBuildJobId']==build_id
assert build['resolution']['jobId']==recovery_id and build['buildWorktreeCleanup']['status']=='passed'
assert recovery['releaseTag']==build['releaseTag']==tag
assert recovery['result']['packageSha256']==build['sealedPackage']['packageSha256']==pkg['packageSha256']
assert not (root/'build'/tag).exists()
for job in (build,recovery):jobs.append({k:job.get(k) for k in ('id','action','releaseTag','status','createdAt','finishedAt','originalBuildJobId','resolution')})
for env,folder in [('test',base),('prod',base/'prod')]:
 runtime=json.loads((folder/(env+'-final-runtime-verification.json')).read_text('utf8'))
 contracts=json.loads((folder/'database-contract-summary.json').read_text('utf8'))
 review=json.loads((folder/(env+'-page-review.json')).read_text('utf8'))
 scheduler=json.loads((folder/('scheduler-'+env+'-audit-20261204.private.json')).read_text('utf8'))
 assert runtime['status']==contracts['status']=='PASS'
 assert runtime['releaseTag']==contracts['releaseTag']==review['releaseTag']==scheduler['releaseTag']==tag
 assert runtime['packageSha256']==contracts['packageSha256']==pkg['packageSha256']
 assert review['status'] in ('PASS','PASS_WITH_OBSERVATIONS') and not review['blockers'] and len(review['checks'])==9
 assert set(scheduler['changed'])==set(scheduler['restored']) and not scheduler.get('intent')
 evidence[env]=dict(runtime=runtime,contracts=contracts,pageStatus=review['status'],pageChecks=[dict(name=c['name'],status=c['status']) for c in review['checks']],pageReviewSha256=hashlib.sha256((folder/(env+'-page-review.json')).read_bytes()).hexdigest(),schedulerRestoredIds=scheduler['restored'])
 for name in (['publish-test'] if env=='test' else ['preflight','promote','accept']):
  jid=json.loads((folder/(name+'-submission.json')).read_text('utf8'))['id']
  job=next(j for j in state['jobs'] if j['id']==jid)
  assert job['status']=='succeeded'
  jobs.append({k:job.get(k) for k in ('id','action','releaseTag','status','createdAt','finishedAt')})
cleanup=[]
for name in ('app-refresh-1204','app-refresh-1205','mt-refresh-1204','mt-refresh-1205'):
 proof=json.loads((task/(name+'-cleanup.json')).read_text('utf8'))
 assert proof['status']=='passed' and not proof['physicalPathExists'] and not proof['registeredAfter']
 assert not (root/name).exists()
 cleanup.append(dict(name=name,status='PASS',proofSha256=hashlib.sha256((task/(name+'-cleanup.json')).read_bytes()).hexdigest()))
slot=json.loads((task/'slot-release-result.json').read_text('utf8'));assert slot['status']=='PASS' and not slot['active']
frontend=json.loads((task/'frontend-restoration-proof.json').read_text('utf8'))
assert frontend['status']==frontend['restorationStatus']=='PASS' and frontend['frontendHttpStatus']==200
assert frontend['backendUnchanged'] and frontend['executorUnchanged']
executor=psutil.Process(68024);assert executor.create_time()==1796215283.485823
assert Path(executor.cwd()).resolve()==(root/'source/ops/spug/release-center').resolve()
result=dict(status='PASS',releaseTag=tag,gitCommit=commit,manifestSha256=pkg['manifestSha256'],packageSha256=pkg['packageSha256'],environments=evidence,jobs=jobs,cleanup=cleanup,slot=slot,stableExecutor=dict(pid=68024,createTime=executor.create_time(),cwd=executor.cwd()),scope='Authorized test and production release only; no review-server promotion. Nine required readonly UI checks per environment; external resource observations retained; no claim of full business write E2E.')
result['localFrontendRestoration']=frontend
(task/'final-release-proof.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(dict(status='PASS',releaseTag=tag,environments=list(evidence),worktreesRemoved=len(cleanup))))
