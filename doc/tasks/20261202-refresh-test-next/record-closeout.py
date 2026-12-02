"""Record closeout only after audit-closeout.py proves completion."""
import json
from pathlib import Path

task=Path(__file__).resolve().parent
result=json.loads((task/'release-result.json').read_text(encoding='utf-8'))
assert result['status']=='PASS' and result['slotReleased']==10 and result['executorUnchanged']
assert result['runtime']['releaseTag']=='2026-12-02-22-39-51'
record='''
## 最终收尾

实测审计 audit-closeout.py PASS，详见 release-result.json。三个自有临时工作区均已物理删除且无 Git 登记；未产生源码新提交，无须合回 int_main。槽位 10 已释放，稳定执行器 PID 68024 的创建时间和 cwd 保持原值，未修改其他任务资源。失败构建目录删除曾报告超时，实际删除完成后凭先前外部 ownershipVerified 回执续办复核通过；续办结果 verifiedTrackedFiles=0 表示当时目录已经不存在，并不表示初次删除前跳过了文件校验。

构建操作为正式 build-release（原失败保留，由 resolve-task 续办同包）；测试操作为 check-prerequisites -> publish-test。最终验证执行 test-actions.py snapshot/observe/metadata、final-runtime.py、真实页面 menu-page-check.cjs、调度恢复、cleanup-owned-worktrees.py、release-slot.ps1 与 audit-closeout.py。命令与失败历史均保留。未执行 mark-tested、promote-prod 或 promote-backup。
'''
document=task/'task.md'
value=document.read_text(encoding='utf-8')
assert '## Current Status\nready_for_closeout' in value and '## 最终收尾' not in value
document.write_text(value.replace('## Current Status\nready_for_closeout','## Current Status\ncompleted',1)+record,encoding='utf-8')
report=task/'verification-report.md'
report.write_text(report.read_text(encoding='utf-8')+record,encoding='utf-8')
log=task/'execution-log.md'
log.write_text(log.read_text(encoding='utf-8')+'\nGREEN: audit-closeout.py -> PASS; all owned worktrees absent/unregistered, slot10 inactive, executor unchanged. ready_for_closeout -> completed. Final records require a scoped Git commit; source/build failure history retained.\n',encoding='utf-8')
fragment='''

## 2026-12-03 refresh-test-next 发布收尾
- 需求：更新 IntRuoyi 并仅发布测试服；固定提交 82e01988789eadbbcf567637fcbb77ee17246f81。
- 执行：正式构建及同包续办、目标预检、publish-test、真实页面只读验收、原 8 项调度恢复、三处自有工作区清理、槽位 10 释放和最终实测审计。
- 结果：测试 58 的 2026-12-02-22-39-51 发布成功，真实镜像/manifest/IMAGE_TAG 一致、UP/200、非维护、无 pending。9 项页面检查通过，10 条观察逐条评审；签名图片初始化等完整业务未验收，不作扩大声明。正式服与审查服未发布。原失败构建和清理超时记录保留。
- 证据：doc/tasks/20261202-refresh-test-next/verification-report.md、release-result.json、execution-log.md。任务 completed，最终记录单独提交。
'''
(task/'request-log-entry.md').write_text(fragment,encoding='utf-8')
requests=task.parents[2]/'docs/request-command-log.md'
prior=requests.read_text(encoding='utf-8')
assert '## 2026-12-03 refresh-test-next 发布收尾' not in prior
requests.write_text(prior+fragment,encoding='utf-8')
print('Closeout records written; scoped commit still required.')
