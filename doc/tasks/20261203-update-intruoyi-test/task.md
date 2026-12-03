# 更新IntRuoyi最新代码并发布测试服
## Current Status
completed
## Goal
同步已确认IntRuoyi源仓最新int_main已提交代码，固定目标SHA；使用本次专用临时发布worktree完成同一releaseTag的build-release和publish-test。仅测试服，不执行mark-tested、promote-prod或promote-backup。
## Milestones
- [x] 核配置、源仓最新提交、执行器/测试服运行态与锁
- [x] 固定来源并创建本次专用发布worktree
- [x] 构建发布同一releaseTag并保留恢复依据
- [x] 真实页面、版本说明、manifest/镜像/UP/200验证
- [x] 自有临时worktree与运行控制台收尾，最终记录进入专属提交
## Expected Verification
operation=SUCCESS、manifest、远端.env IMAGE_TAG、backend/frontend实际镜像tag一致；backend health=UP、frontend HTTP200，真实登录页面、版本号和变更说明通过。构建输入只含目标提交，收尾物理路径/Git登记均核对。
## 经验门禁
- Trigger：更新源码、测试发布、worktree与真实页面验证。
- Preflight check：读取release-backup-restore、release-agent-checklist、server-access、login-access、worktree-memory命中门禁；验证私密配置源仓路径和目标，前序自有修复任务completed。
- Blocker：未知来源/dirty发布输入、任务锁冲突、备份恢复依据不足、manifest/迁移合同不符、缺真实页面入口、验证失败。
- Verification：固定SHA/tag并逐阶段留证；任何高风险动作前先记录experience-preflight PASS；页面通过真实前端登录操作。
- Forbidden action：禁止发布正式/备份服、拼接tag、跳过备份/合同/健康检查、清理他人工作区、暴露凭据、复用前轮发布worktree。
- Evidence：execution-log.md及脱敏回执。索引细则分段读取后追加对应阶段要求。
## 设计约束检查
- 是否引入fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，沿用正式发布链和固定来源。
- 是否存在临时补丁或绕过：否。

## 当前证据
- origin/int_main最新来源fd0eaafc5b6af1c282b5dd7a7050059dd7ecbe47；修复迁移准入后固定7f5d393e283d00bce4ef25b44c623a9812aeb602，已快进融合应用int_main，93个既有未提交文件保持。
- 维护临时worktree：C:/SpugHandoff/release/mt-test-1203@d5f834f，无新提交；应用预检/修复worktree：C:/SpugHandoff/release/app-test-1203，产生修复提交并已融合。
- 正式构建专用worktree：C:/SpugHandoff/release/build/2026-12-03-18-44-40，目标7f5d393e；build-release JOB-f05a5b35d5清理超时失败保留，同包续办JOB-01193f6b8d成功，构建工作区已删除。
- 同一releaseTag固定2026-12-03-18-44-40，后续仅publish-test。
- 应用登记5项和真实MySQL准入4项PASS，历史迁移/旧包摘要PASS，实际测试目标只读前检PASS。页面范围见acceptance-scope.md。
- publish-test JOB-e769cf9e35成功，OP-79ff8ba8544842c22eea成功；恢复材料完整，运行态PASS、真实页面9项PASS_WITH_OBSERVATIONS；原8项调度已恢复并读回，恢复后UP/200/同版本。
- 剩余应用/维护预检worktree及槽位清理待完成，随后提交最终记录；运行控制台始终使用稳定source路径，未重启或改配置。

## 最终收尾

audit-closeout.py PASS，见release-result.json。三个自有临时worktree均物理删除且无Git登记，槽位10释放，稳定执行器68024及创建时间/cwd未变。应用修复提交7f5d393e283d00bce4ef25b44c623a9812aeb602已合入int_main并以同一提交验证；维护发布worktree未产生新提交。未改其他任务资源。

构建原任务JOB-f05a5b35d5在封包后清理超时FAILED，原失败保留；正式resolve-task JOB-01193f6b8d验证同一原包并完成清理/NAS后SUCCEEDED。publish-test JOB-e769cf9e35及远端OP-79ff8ba8544842c22eea成功。全程只有releaseTag 2026-12-03-18-44-40，未重编或拼接版本，未执行mark-tested、promote-prod、promote-backup。

验证命令：登记与真实MySQL9项回归、candidate/target预检、test-actions.py snapshot/observe/metadata、final-runtime.py、inspect-deployment.py、真实页面menu-page-check.cjs、scheduler-control.cjs pause/restore、cleanup-owned-worktrees.py、release-slot.ps1、audit-closeout.py。首两轮页面菜单脚本失败原件保留，第三轮9项通过；10条观察逐项评审。原8项定时任务恢复后再次核UP/200及版本、镜像、manifest/.env一致。
