# 晋级已验收包到正式服
## Current Status
completed
## 目标
按用户2026-12-04授权，将测试服已验收2026-12-04-10-07-17 / e72db17db409b32230987c178be703f882dff845同包晋级正式服。不重新构建，不部署59。
## 里程碑与预期验证
1. 核正式流程、原测试验收、同包身份、目标状态、活动任务、迁移与恢复依据。
2. 新建本次专用维护worktree，正式mark-tested及promote-prod。
3. 核operation、manifest、IMAGE_TAG、双镜像、UP/200、全量数据库契约、页面版本变更说明、调度恢复与pending解除。
4. ready_for_closeout后清理自有worktree、稳定执行器路径核验、记录提交后completed。
## 设计约束检查
- 是否引入fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，正式同包晋级与恢复合同。
- 是否存在临时补丁或绕过：否。
## 经验门禁
- Trigger：已验收测试包正式晋级。
- Preflight check：读取server/login/release/worktree与checklist；核精确包、历史与当前目标、迁移计划、恢复记录、锁与运行任务。
- Blocker：身份不一致、未知并发、数据库契约失败、恢复依据缺失、必要页面失败。
- Verification：真实正式回执与页面、运行态全项一致，调度恢复、工作区清理。
- Forbidden action：不补业务数据、不改旧迁移或不可变包、不触碰NAS挂载、不部署59、不操作无关任务。
- Evidence：execution-log.md、前序任务发布证据及本轮受保护回执。

## 最终验证
部署及验收开放成功，独立运行态PASS、9项真实页面检查通过并审定观察项、三阶段全量当前数据库契约PASS、原7调度已恢复。维护worktree清理PASS，无新提交无需融合，无槽位；稳定执行器未变。详见release-result.md、final-runtime.json与cleanup-proof.json。
