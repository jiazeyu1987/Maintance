"""Create sanitized final proof only after all release and closeout gates pass."""
import hashlib,json,subprocess,sqlite3
from pathlib import Path
import psutil
task=Path(__file__).resolve().parent
private=Path('C:/SpugHandoff/release/private/refresh-test-prod-20261206')
def read(p):return json.loads(p.read_text('utf8'))
pins=read(task/'helper-pins.json')
result=dict(status='PASS',releaseTag=pins['releaseTag'],gitCommit=pins['commit'],packageSha256=pins['packageSha256'],manifestSha256=pins['manifestSha256'],environments={},cleanup={})
for env,folder in [('test',private),('prod',private/'prod')]:
    runtime=read(folder/f'{env}-final-runtime-verification.json')
    contracts=read(folder/'database-contract-summary.json')
    pages=read(folder/f'{env}-page-review.json')
    indexes=read(private/f'{env}-new-index-verification.json')
    scheduler=read(task/f'{env}-scheduler-restoration.json')
    assert runtime['status']==contracts['status']==indexes['status']=='PASS'
    assert runtime['gitCommit']==pins['commit'] and runtime['releaseTag']==pins['releaseTag']
    assert runtime['packageSha256']==contracts['packageSha256']==pages['packageSha256']==pins['packageSha256']
    assert pages['status'] in ('PASS','PASS_WITH_OBSERVATIONS') and not pages['blockers']
    assert len(pages['checks'])==9 and all(c['status']=='PASS' for c in pages['checks'])
    assert scheduler['status']=='PASS_WITH_OBSERVATIONS' and not scheduler['blockers']
    result['environments'][env]=dict(runtime=runtime,databaseContracts=contracts,indexMigrations='PASS',pages=dict(status=pages['status'],checks=9,receiptSha256=pages['receiptSha256']),schedulerRestored=scheduler['restored'])
for name in ['app-refresh-1206','mt-refresh-1206']:
    proof=read(task/f'{name}-cleanup.json')
    assert proof['status']=='passed' and not proof['registeredAfter'] and not proof['physicalPathExists'] and not Path(proof['path']).exists()
    result['cleanup'][name]=proof
slot=read(task/'slot-release-result.json');assert slot['status']=='PASS' and not slot['active'] and slot['otherReservationsUnchanged']
result['slot']=slot
baseline=read(task/'workspace-baseline.json')['executor'][0]
proc=psutil.Process(baseline['pid'])
assert proc.create_time()==baseline['createTime'] and Path(proc.cwd())==Path(baseline['cwd'])
result['stableExecutor']=dict(pid=proc.pid,createTime=proc.create_time(),cwd=proc.cwd(),unchanged=True)
repo='C:/Users/D01021/Documents/ChatGPT/IntRuoyi'
with sqlite3.connect('file:C:/SpugHandoff/release/state/state.sqlite3?mode=ro',uri=True) as db:
    state=json.loads(db.execute('SELECT payload FROM release_state WHERE id=1').fetchone()[0])
original=next(j for j in state['jobs'] if j['id']=='JOB-726b8490e3')
recovery=next(j for j in state['jobs'] if j['id']=='JOB-a63aedb916')
assert original['status']=='failed' and recovery['status']=='succeeded' and original['resolution']['jobId']==recovery['id']
build=original['buildWorktreeCleanup']
assert build['status']=='passed' and not build['registeredAfter'] and not build['physicalPathExists'] and not Path(build['path']).exists()
registrations=subprocess.check_output(['git','-C',repo,'worktree','list','--porcelain']).decode('utf8').replace('\\','/').lower()
assert build['path'].replace('\\','/').lower() not in registrations
result['cleanup']['build']=build
result['buildResolution']=dict(originalJob=original['id'],originalStatus=original['status'],recoveryJob=recovery['id'],recoveryStatus=recovery['status'])
head=subprocess.check_output(['git','-C',repo,'rev-parse','HEAD']).decode().strip()
assert head==pins['commit']
result['mainCommit']=head
validation=read(task/'final-validation.json');assert validation['status']=='PASS' and validation['commit']==head
result['validation']=dict(frontendTests=79,backendTests=475,realMySqlSuites=2,inputIdentityReason=validation['identityReason'])
(task/'final-release-proof.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
report='''# 发布结果

已完成：最新 int_main 更新、测试服发布、同一版本晋级正式服并开放。

- 版本：`2026-12-06-02-11-47`。
- 源码：`1cb7cb3f1ced0ff3f57f33ba11bc4664633b19d2`，基于本轮获取的最新 `18443d780`，补齐两份已有索引迁移登记及两份真实 MySQL 测试临时存储配置；已推送、合回主工作区。
- 同一包 SHA256：`b26cde9024a886510aa5e9536ba83d7d12ae4948ffd6490d7102e91147f32ab1`。
- 测试：`JOB-0be0fe263f`；正式晋级：`JOB-a9cc90554d`；正式开放：`JOB-91e403a772`，全部成功。
- 两服 manifest、IMAGE_TAG、实际双镜像一致，后端 UP、前端 HTTP 200；维护关闭、运行开启及来源同步无 pending。
- 两服四个阶段各 10 项数据库契约通过，两新增索引结构、迁移摘要及 APPLIED 台账通过；各 9 项真实页面验收通过。
- 测试原 8 项、正式原 7 项调度经真实页面全部恢复；没有主动执行业务同步。
- 前端 79 项、后端 475 项、两份真实 MySQL 回归及迁移登记检查通过。测试执行输入与最终提交按文件摘要绑定，详见 final-validation.json；不是把旧 HEAD 标签冒充最终提交执行记录。
- 本任务应用、维护及构建临时工作区均已删除，slot11 已释放；稳定发布控制台保持原 PID/路径，本任务没有启动本地前后端服务。

验收观察保留：外部统计连接失败、外部装饰头像 502，以及验收事先声明的只读 POST 拦截，逐项审阅均不影响必要页面请求。部分真实列表为空，如实记录；未声称完整业务写入 E2E。

原构建清理超时和页面命令缺参失败保留原件。构建通过正式 resolve-task 续办完成原包登记，未换包重建；当前执行器在测试技术验收成功时自动置 tested。正式恢复依据按已配置外部恢复合同核验，本轮未声称独立恢复演练。此次授权只涉及测试 58 与正式 57，未部署 59。

脱敏证据见 final-release-proof.json、execution-log.md；私密原始回执留存本机受保护目录，不入 Git。
'''
(task/'release-result.md').write_text(report,encoding='utf8')
p=task/'task.md';s=p.read_text('utf8');start=s.index('## Current Status\n');end=s.index('\n## ',start+3)
s=s[:start]+'## Current Status\ncompleted — 同包021147/1cb7测试及正式发布、开放和验收通过；原调度全部恢复，本任务工作区已删除，slot11释放，稳定控制台未变；最终证据见release-result.md及final-release-proof.json。'+s[end:]
s+='\n## 里程碑结果\n1. 最新源码核验及主工作区更新：PASS，原93项改动在快进时逐文件摘要保留。\n2. 隔离构建验证及修复合回：PASS，最终提交1cb7，原构建清理故障经正式续办消除。\n3. 同包两服发布与真实验收：PASS，调度恢复完成。\n4. 清理与稳定控制台核验：PASS；本记录将单独选择性提交。\n'
p.write_text(s,encoding='utf8')
with (task/'execution-log.md').open('a',encoding='utf8') as f:
    f.write('\nGREEN: closeout-worktrees.py -> PASS；应用1cb7工作区新提交已合回int_main，维护56a627工作区无新提交，两路径及Git登记均删除；构建工作区早前正式续办已删除。GREEN: release-owned-slot.ps1 -> PASS；slot11失活，无监听，其他预约未变。GREEN: finalize-records.py -> PASS；稳定执行器68024及创建时间/源路径未变，两服证据绑定同包；状态completed，选择性提交本任务记录及共享日志自有段落。\n')
paragraph='- 2026-12-06 refresh-test-prod closeout: 最新源码1cb7已推送合回；同包2026-12-06-02-11-47测试58及正式57晋级/开放成功，运行/契约/索引/9页面验收通过，原8/7调度恢复；本任务临时工作区删除、slot11释放、稳定执行器未变。构建清理及页面调用历史失败完整保留。无凭据输出。'
for p in [task/'request-command-log.md',task.parents[2]/'docs/request-command-log.md']:
    with p.open('a',encoding='utf8') as f:f.write('\n\n'+paragraph+'\n')
for name in ['task.md','release-result.md','execution-log.md','request-command-log.md']:
    assert '\ufffd' not in (task/name).read_text('utf8')
print(json.dumps(dict(status='PASS',releaseTag=pins['releaseTag'],cleanup=list(result['cleanup']))))
