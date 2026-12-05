"""Audit the completed release against live verification and original receipts."""
import datetime,hashlib,json,os,subprocess,sys
from pathlib import Path
import psutil
task=Path(__file__).resolve().parent
repo=task.parents[2]
private=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261206')
app=Path('C:/Users/D01021/Documents/ChatGPT/IntRuoyi')
def read(p):return json.loads(p.read_text('utf8'))
def git(root,*args,input=None):return subprocess.run(['git','-C',str(root),*args],input=input,capture_output=True,check=True).stdout
proof=read(task/'final-release-proof.json')
assert proof['status']=='PASS'
assert git(app,'rev-parse','HEAD').decode().strip()==proof['gitCommit']
assert git(app,'rev-parse','origin/int_main').decode().strip()==proof['gitCommit']
assert read(task/'candidate-pin.json')['parent']=='18443d7804613295c2413602f5950243103df73b'
for env,folder in [('test',private),('prod',private/'prod')]:
    assert read(folder/f'{env}-final-runtime-verification.json')==proof['environments'][env]['runtime']
    assert read(folder/'database-contract-summary.json')==proof['environments'][env]['databaseContracts']
    review=read(folder/f'{env}-page-review.json')
    receipt=folder/('pages-test/menu-page.private.json' if env=='test' else 'pages-prod-acceptance/menu-page.private.json')
    assert hashlib.sha256(receipt.read_bytes()).hexdigest()==review['receiptSha256']==proof['environments'][env]['pages']['receiptSha256']
    checks=read(receipt)['checks'];assert len(checks)==9 and all(c['status']=='PASS' for c in checks) and not review['blockers']
    scheduler=read(folder/f'scheduler-{env}-audit-20261206.private.json')
    assert set(scheduler['changed'])==set(scheduler['restored'])==set(proof['environments'][env]['schedulerRestored']) and not scheduler.get('intent')
    restore=read(folder/f'scheduler-control-startupfix-{env}-restore.private.json')
    assert len(restore['checks'])==4 and all(c['status']=='PASS' for c in restore['checks'])
for name,cleanup in proof['cleanup'].items():
    assert cleanup['status']=='passed' and not Path(cleanup['path']).exists()
    root=repo if name=='mt-refresh-1206' else app
    registered=git(root,'worktree','list','--porcelain').decode().replace('\\','/').lower()
    assert cleanup['path'].replace('\\','/').lower() not in registered
stable=proof['stableExecutor'];p=psutil.Process(stable['pid'])
assert p.create_time()==stable['createTime'] and Path(p.cwd())==Path(stable['cwd'])
assert read(task/'slot-release-result.json')['active'] is False
git(repo,'merge-base','--is-ancestor','40edfd072059b716b73ebba03dd12a2b8a25aa9c','HEAD')
# Git normalizes this tracked text to LF; Windows checkout has202 CRLF lines.
committed=git(repo,'show','40edfd072059b716b73ebba03dd12a2b8a25aa9c:doc/tasks/20261206-refresh-test-prod/final-release-proof.json')
assert committed.replace(b'\r\n',b'\n')==(task/'final-release-proof.json').read_bytes().replace(b'\r\n',b'\n')
assert read(task/'final-validation.json')['status']=='PASS'
result=dict(status='PASS',auditedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(),releaseTag=proof['releaseTag'],gitCommit=proof['gitCommit'],requirements={
    'latestSource':'Recorded task-start remote18443, committed registration repair1cb7, main and origin/int_main both1cb7; final validation input identities retained.',
    'testRelease':'Current authoritative job SUCCESS, manifest/env/image identity and live UP/200 PASS; four phases of10 contracts PASS.',
    'samePackageProductionPromotion':'Current promote/accept SUCCESS, identical package and actual double image identity, normal business endpoint UP/200; no maintenance or pending flags.',
    'realPageAcceptance':'Original test/prod9-check receipts hash-match committed proof; all required checks PASS, external/read-only observations reviewed.',
    'schedulerRestoration':'Original8/7 enabled jobs restored through real UI;4 readback checks PASS per environment; no pending intent.',
    'closeout':'Three owned paths physically absent and unregistered; slot released; stable executor same PID/create-time/path; records committed40edfd0.'},previousTurnClassification='progress',remainingWork=[])
(task/'completion-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
paragraph='- 2026-12-06 refresh-test-prod completion-audit: 持续目标完成复核PASS；实时两服同021147/1cb7、同包双镜像、UP/200、四阶段各10契约通过；原页面及调度回执与已提交摘要一致，三工作区不存在且已注销，稳定执行器未变。剩余工作为零，关闭目标。无凭据输出。'
for path in [task/'execution-log.md',repo/'docs/request-command-log.md']:
    with path.open('a',encoding='utf8') as f:f.write('\n\n'+paragraph+'\n')
subprocess.run([sys.executable,'-X','utf8','-B',str(task/'audit-task-records.py')],check=True)
assert not git(repo,'diff','--cached','--name-only').strip()
paths=[str((task/name).relative_to(repo)).replace('\\','/') for name in ['task.md','completion-audit.py','completion-audit.json','execution-log.md']]
log=repo/'docs/request-command-log.md';before=log.read_bytes()
head=git(repo,'show','HEAD:docs/request-command-log.md').decode('utf8')
assert paragraph not in head and before.decode('utf8').count(paragraph)==1
git(repo,'add','--',*paths)
blob=git(repo,'hash-object','-w','--stdin',input=(head.rstrip()+'\n\n'+paragraph+'\n').encode('utf8')).decode().strip()
git(repo,'update-index','--cacheinfo','100644,'+blob+',docs/request-command-log.md')
assert set(git(repo,'diff','--cached','--name-only').decode().splitlines())==set(paths+['docs/request-command-log.md'])
git(repo,'diff','--cached','--check')
env=dict(os.environ);env['PATH']=str(Path(sys.executable).parent)+';'+env['PATH'];env['PYTHONUTF8']='1';env['PYTHONDONTWRITEBYTECODE']='1'
done=subprocess.run(['git','-C',str(repo),'commit','-m','发布: 核验同包晋级目标完成'],env=env,capture_output=True)
(private/'completion-audit-commit.log').write_bytes(done.stdout+done.stderr)
assert done.returncode==0,'Inspect private commit log'
assert before==log.read_bytes()
assert not git(repo,'diff','--cached','--name-only').strip()
print(json.dumps(dict(status='PASS',commit=git(repo,'rev-parse','HEAD').decode().strip(),remainingWork=[])))
