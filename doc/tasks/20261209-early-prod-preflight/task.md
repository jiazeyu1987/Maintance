# 构建期间正式服只读预检
## Current Status
in_progress
## 目标与里程碑
在明确选择正式目标的构建中并行执行只读起点差异检查；保留部署即时准入。设计、BDD/RED、实现、GREEN/回归、提交后交主 agent 集成。
## 设计约束检查
- 是否引入 fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，独立证据与显式授权，不复用为晋级许可。
- 是否存在临时补丁或绕过：否。
## 经验门禁
- Trigger：构建并发预检。
- Preflight check：固定提交、独立 worktree、明确目标、只读探针、完整终态合流。
- Blocker：未知目标、状态保存失败、探针失败、不明确副作用。
- Verification：BDD / RED / GREEN / REGRESSION，默认不访问正式、重叠、失败传播、最终准入保持。
- Forbidden action：不改登记、不部署、不把早期证据当晋级许可、不吞失败。
- Evidence：execution-log.md、测试回执。
## 工作区
C:/Users/D01021/.codex/worktrees/early-prod-preflight-1209/Maintance；基线 1b6609eb；待提交和主 agent 融合清理。
