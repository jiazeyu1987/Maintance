"""Require release, UI, scheduler and cleanup evidence before final completion."""
import json,sys,sqlite3,subprocess
from pathlib import Path
import psutil
task=Path(__file__).resolve().parent;root=Path('C:/SpugHandoff/release');private=root/'private/latest-7e8ece9d-20261206'
mode=sys.argv[1];assert mode in ('ready','complete')
def read(p):return json.loads(p.read_text('utf8'))
pins=read(task/'helper-pins.json');tag=pins['releaseTag'];commit=pins['commit']
proof=dict(status='PASS',releaseTag=tag,gitCommit=commit,packageSha256=pins['packageSha256'],manifestSha256=pins['manifestSha256'],environments={})
for env,folder in [('test',private/'test-retry1'),('prod',private/'prod')]:
 runtime=read(folder/f'{env}-final-runtime-verification.json');contracts=read(folder/'database-contract-summary.json');pages=read(folder/f'{env}-page-review.json')
 assert runtime['status']==contracts['status']=='PASS' and runtime['operation']=='SUCCESS'
 assert runtime['releaseTag']==contracts['releaseTag']==pages['releaseTag']==tag and runtime['gitCommit']==commit
 assert runtime['packageSha256']==contracts['packageSha256']==pages['packageSha256']==pins['packageSha256']
 assert runtime['manifestSha256']==contracts['manifestSha256']==pins['manifestSha256']
 assert runtime['backendHealth']=='UP' and runtime['frontendHttpStatus']==200 and runtime['IMAGE_TAG']==tag
 assert not runtime['maintenance'] and not runtime['runtimeOpeningPending'] and not runtime['backupSourceBindingPending']
 assert len(pages['checks'])==9 and all(x['status']=='PASS' for x in pages['checks']) and not pages['blockers']
 audit=read(folder/f'scheduler-{env}-audit-20261206.private.json')
 enabled={j['id'] for j in audit['originalJobs'] if j['status']==1}
 assert set(audit['changed'])==set(audit['restored'])==enabled and not audit.get('intent')
 for phase in ('pause','restore'):
  review=read(task/f'{env}-scheduler-{phase}-review.json');assert review['releaseTag']==tag and not review['blockers'] and set(review['ids'])==enabled
 proof['environments'][env]=dict(runtime=runtime,contracts=contracts,pages=dict(status=pages['status'],checks=9,receiptSha256=pages['receiptSha256']),restoredSchedulerIds=sorted(enabled))
with sqlite3.connect((root/'state/state.sqlite3').as_uri()+'?mode=ro',uri=True) as db:state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
assert not any(j['status'] in ('running','queued') for j in state['jobs'])
build=next(j for j in state['jobs'] if j['id']=='JOB-c82ea26c5b');recovery=next(j for j in state['jobs'] if j['id']=='JOB-478822d906')
assert build['status']=='failed' and recovery['status']=='succeeded' and build['resolution']['jobId']==recovery['id']
assert build['buildWorktreeCleanup']['status']=='passed' and not Path(build['buildWorktree']).exists()
failed=next(j for j in state['jobs'] if j['id']=='JOB-fc02653259');assert failed['status']=='failed' and not failed.get('effectsStarted') and failed['resolution']['jobId']=='JOB-f38ff606cd'
proof['history']=dict(originalBuild=build['id'],buildRecovery=recovery['id'],originalTest=failed['id'],testReconciliation=failed['resolution']['jobId'])
validation=read(task/'final-validation.json');assert validation['status']=='PASS' and validation['commit']==commit
proof['validation']=dict(backendTests=24,frontendTests=12,commit=commit)
repo='C:/Users/D01021/Documents/ChatGPT/IntRuoyi'
assert subprocess.check_output(['git','-C',repo,'rev-parse','HEAD']).decode().strip()==commit
assert subprocess.check_output(['git','-C',repo,'branch','--show-current']).decode().strip()=='int_main'
process=psutil.Process(68024);assert process.create_time()==1796215283.485823
assert Path(process.cwd())==root/'source/ops/spug/release-center'
proof['stableExecutor']=dict(pid=process.pid,createTime=process.create_time(),cwd=process.cwd())
proof['cleanup']={'build':build['buildWorktreeCleanup']}
status='ready_for_closeout'
if mode=='complete':
 for name in ('app-latest-7e8ece9d','mt-latest-7e8ece9d'):
  result=read(task/f'{name}-cleanup.json');assert result['status']=='passed' and not result['registeredAfter'] and not result['physicalPathExists'] and not Path(result['path']).exists()
  proof['cleanup'][name]=result
 proof['approvedSpaceCleanup']=read(task/'approved-space-cleanup-result.json');assert proof['approvedSpaceCleanup']['status']=='PASS'
 status='completed'
(task/('final-release-proof.json' if mode=='complete' else 'ready-for-closeout-proof.json')).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
p=task/'task.md';s=p.read_text('utf8');start=s.index('## Current Status\n');end=s.index('\n## ',start+3)
s=s[:start]+'## Current Status\n'+status+' — 193958/7e8同包测试及正式晋级、开放、运行态/契约/各9页面通过，两服原调度恢复。'+('本任务临时工作区已删除，稳定执行器未变；最终记录待选择性提交。' if mode=='complete' else '剩余自有工作区清理和最终记录提交。')+s[end:];p.write_text(s,encoding='utf8')
with (task/'execution-log.md').open('a',encoding='utf8') as f:f.write('\nGREEN: finalize-records.py '+mode+' -> PASS；两服同包、数据库契约、真实页面及调度恢复证据均通过。状态'+status+'，构建与首次测试失败保留原件，不宣称完整业务写入E2E。\n')
if mode=='complete':
 rows=['# 发布结果','',f'版本 `{tag}`，源码 `{commit}`，已完成测试服发布及同包晋级正式服。','',f"- 包 SHA256：`{pins['packageSha256']}`。",'- 两服运行回执 SUCCESS，manifest、IMAGE_TAG和实际双镜像一致；后端 UP、前端 HTTP 200，维护关闭且无 pending。','- 两服数据库契约通过，各 9 项真实只读页面检查通过；观察事件逐项保留审阅。','- 后端 24 项、前端 12 项提交绑定回归通过。','- 本任务应用、维护和构建临时工作区均已删除；没有启动本地前后端服务，稳定执行器原 PID/路径未变。','']
 for env,evidence in proof['environments'].items():rows.append(f"- {env}：任务 {', '.join(evidence['runtime']['jobs'])}，恢复原启用调度 {len(evidence['restoredSchedulerIds'])} 项。")
 rows+=['','历史问题：构建工作区删除超时经正式同包续办处理；首次测试发布在停写前被空间门禁阻止，调度恢复及失败核销完成后，按用户批准清理两个历史重复包，再同包重试。预检参数错误保留原回执。','验收边界：外部统计/装饰头像失败及预声明只读 POST 拦截作为逐项观察保留；部分列表为空，如实记录。本轮不宣称完整业务写入 E2E，不部署 59，不宣称独立恢复演练。']
 (task/'release-result.md').write_text('\n'.join(rows)+'\n',encoding='utf8')
 paragraph='- 2026-12-06 latest-7e8ece9d closeout: 最新源码7e8及同包193958测试58、正式57晋级与开放成功；两服运行/契约/9页面及原调度恢复通过，自有临时工作区删除，稳定执行器保持。原构建与测试失败历史保留，经正式续办和批准空间清理后完成。无凭据输出。'
 for p in (task/'request-command-log.md',task.parents[2]/'docs/request-command-log.md'):
  with p.open('a',encoding='utf8') as f:f.write('\n\n'+paragraph+'\n')
print(json.dumps(dict(status=status,releaseTag=tag)))
