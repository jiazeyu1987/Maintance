import json
from pathlib import Path
task=Path(__file__).resolve().parent
result=json.loads((task/'release-result.json').read_text(encoding='utf-8'))
assert result['status']=='PASS' and result['slotReleased']==10 and result['executorUnchanged']
runtime=result['runtime']
assert runtime['releaseTag']=='2026-12-03-18-44-40'
record='''
## 最终收尾

audit-closeout.py PASS，见release-result.json。三个自有临时worktree均物理删除且无Git登记，槽位10释放，稳定执行器68024及创建时间/cwd未变。应用修复提交7f5d393e283d00bce4ef25b44c623a9812aeb602已合入int_main并以同一提交验证；维护发布worktree未产生新提交。未改其他任务资源。

构建原任务JOB-f05a5b35d5在封包后清理超时FAILED，原失败保留；正式resolve-task JOB-01193f6b8d验证同一原包并完成清理/NAS后SUCCEEDED。publish-test JOB-e769cf9e35及远端OP-79ff8ba8544842c22eea成功。全程只有releaseTag 2026-12-03-18-44-40，未重编或拼接版本，未执行mark-tested、promote-prod、promote-backup。

验证命令：登记与真实MySQL9项回归、candidate/target预检、test-actions.py snapshot/observe/metadata、final-runtime.py、inspect-deployment.py、真实页面menu-page-check.cjs、scheduler-control.cjs pause/restore、cleanup-owned-worktrees.py、release-slot.ps1、audit-closeout.py。首两轮页面菜单脚本失败原件保留，第三轮9项通过；10条观察逐项评审。原8项定时任务恢复后再次核UP/200及版本、镜像、manifest/.env一致。
'''
document=task/'task.md'
value=document.read_text(encoding='utf-8')
assert '## Current Status\nready_for_closeout' in value and '## 最终收尾' not in value
value=value.replace('## Current Status\nready_for_closeout','## Current Status\ncompleted',1)
value=value.replace('- [ ] 自有临时worktree与运行控制台收尾，提交最终记录','- [x] 自有临时worktree与运行控制台收尾，最终记录进入专属提交')
document.write_text(value+record,encoding='utf-8')
report=f'''# 测试服发布结果

- 环境：172.30.30.58，入口http://172.30.30.58:8081。
- 版本：{runtime['releaseTag']}；来源：{runtime['gitCommit']}，已融合应用int_main。
- 发布：{runtime['jobId']} / {result['operationId']}，SUCCESS。
- 运行：backend UP、frontend HTTP200、非维护、无opening pending；manifest、.env和实际容器镜像完全对应同包。
- package SHA256：{runtime['packageSha256']}。
- manifest SHA256：{runtime['manifestSha256']}。
- 数据库合同：after-migrations、before-backend-open、before-public-open均PASS，每阶段10项；两项新迁移由正式发布器执行，恢复数据库及数据卷原件保留。
- 页面：真实admin登录，9项基础冒烟通过；10条非阻断观察均逐条记录。外部统计/头像资源失败仍未修复，只读拦截的工作台context、签名图片初始化不是已验收业务。排产/下载流水真实空列表，操作日志列表真实2162项；未造数据。
- 调度：原8项启用任务全部恢复，其他28项保持。
- 清理：三处自有临时worktree删除，槽位10释放，稳定执行器未切换或重启。
- 边界：只发布测试服；未进行正式晋级或完整业务E2E。

公开核验：release-result.json、execution-log.md；私密原始证据位于C:/SpugHandoff/release/private/update-test-20261203，含首轮失败和逐条页面评审，不提交凭据或私密原件。
'''
(task/'verification-report.md').write_text(report+record,encoding='utf-8')
log=task/'execution-log.md'
log.write_text(log.read_text(encoding='utf-8')+'\nGREEN: audit-closeout.py -> PASS；所有自有工作区物理/登记均已删除、槽位10释放、执行器稳定，任务ready_for_closeout -> completed，最终记录独立提交。\n',encoding='utf-8')
fragment='''

## 2026-12-03 update-intruoyi-test 发布收尾
- 需求：更新IntRuoyi最新代码并仅发布测试服。
- 执行：同步origin/int_main，补齐两迁移登记/物料目标前检并9项回归；修复提交7f5d393e融合主线；固定同包构建、清理超时后的正式续办、目标准入、publish-test、真实页面和运行态验收、8项调度恢复、三处自有工作区清理和槽位释放。
- 结果：测试58的2026-12-03-18-44-40成功，UP/200、manifest/.env/实际镜像一致，9项页面基础冒烟通过并逐条保留10观察。构建和前两次页面脚本失败原件保留。未执行正式/备份晋级，未声称完整业务E2E。
- 证据：doc/tasks/20261203-update-intruoyi-test/verification-report.md、release-result.json、execution-log.md。任务completed，最终记录独立提交。
'''
(task/'request-log-entry.md').write_text(fragment,encoding='utf-8')
requests=task.parents[2]/'docs/request-command-log.md'
prior=requests.read_text(encoding='utf-8')
assert '## 2026-12-03 update-intruoyi-test 发布收尾' not in prior
requests.write_text(prior+fragment,encoding='utf-8')
print('Final closeout records written; scoped commit required.')
