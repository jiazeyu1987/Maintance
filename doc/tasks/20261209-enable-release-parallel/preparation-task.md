# 测试服提前准备启用复核

## Current Status
ready_for_closeout — UI 已加入提前正式服只读起点检查选项；测试服停写备份源码能力本已存在并通过本地合同回归。等待主 agent 融合安装。

## 目标与里程碑
核既有 prepareTest 并行及失败恢复合同，为 agent2 的 earlyProdOriginCheck 能力增加显式 UI 入口；按 BDD/TDD 验证，提交交主 agent 融合安装。不实际停服或发布。
工作区 C:/Users/D01021/.codex/worktrees/parallel-test-preparation-1209/Maintance；基线 1b6609eb；分支 codex/parallel-test-preparation-1209。

## 设计约束检查
- 是否引入 fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，保留明确停写意图、持续预约及恢复责任。
- 是否存在临时补丁或绕过：否。

## 经验门禁
- Trigger：准备并行能力启用。
- Preflight check：已读测试准备、worktree、发布备份规则和经验索引；资源检查先于测试准备，完整依赖闭包安装。
- Blocker：未知写者/恢复状态、缺预算、任一分支失败或身份漂移。
- Verification：93项准备/构建/资源回归及 UI 参数合同通过。预算失败不触发准备已有独立集成负向测试。远端真实备份恢复留待稳定执行器配置预算后的独立发布验收。
- Forbidden action：不默认停服、不跳过备份、不用普通关闭失败清除准备责任、不主动操作服务器。
- Evidence：preparation-execution-log.md。
