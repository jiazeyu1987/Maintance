# 发布构建与清理流程优化

## Current Status
completed — 实现6010429f已融合int_main并安装；177项融合、66项实际安装回归通过，实际UI入口已生效；6017个受控文件核验后本任务worktree已删除且Git已注销，最终运行身份/历史/配置/UI复核通过。

## 目标与范围
减少封存包后等待本地清理、完整源码扫描的重复元数据读取和镜像上下文的重复输入；补可审计阶段计时。采用持久清理状态机，保留每次新建固定提交worktree与全部恢复/身份门禁。不直接改备份频率或迁移服务器。本任务不重新发布业务版本。

已核pnpm现有缓存/硬链接完整性策略。本轮不共享跨worktree可变node_modules或target，也不引入缺少进程树取消及资源门禁的并行编译；后续依据真实阶段计时决定是否推进。镜像上下文逻辑输入减半不等于实际Docker耗时减半。

## 里程碑与预期验证
1. 核源码/运行差异、活动任务和工作区基线，建立隔离实现目录。
2. BDD与失败测试：封存后清理pending可并行但未关闭、异常隔离、重启续办和缓存身份拒绝。
3. 子代理驱动重构、最小实现、回归与真实文件/进程验证，测量收益。
4. 实现提交、融合验证；唯一执行器空闲且安装前检通过后安装本地稳定实现并核历史保持。
5. 删除自有工作区、恢复稳定控制台、完成最终记录提交。

里程碑1–5全部完成；无剩余阻塞。最终任务记录单独提交，与实现提交分离。

隔离目录：C:/SpugHandoff/release/pipeline-20261207；基线0e93744d42b017572a989c2f629fbbb11ea08ce9；分支codex/release-pipeline-20261207；产生实现提交6010429f718dd8f3757e4e4de1b74f1cbd4a07ac，已fast-forward合回int_main并在同一合并结果验证。没有进行业务构建或服务器发布（业务构建命令：未执行）；验证命令和结果见execution-log.md及merged-regression.json。工作区已删除、Git登记已注销，worktree-cleanup.json与final-verification.json双重核验通过。稳定执行器PID66224，路径C:/SpugHandoff/release/source/ops/spug/release-center；其他任务及8081未停止。

## 设计约束检查
- 是否引入fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，按包生命周期和持久清理状态分离职责，减少重复处理。
- 是否存在临时补丁或绕过：否。

## 经验门禁
- Trigger：发布执行器重构、缓存和清理并行、普通脚本安装。
- Preflight check：读取release-backup-restore、worktree-memory/restrictions、清理容量checklist及安装权限探针门禁；核当前提交、脏文件归属、稳定执行器与活动任务。AGENTS要求重构采用Subagent-Driven Development。
- Blocker：包未完整封存/校验，清理身份未知，未合并提交，未知文件/消费者，状态持久化或异常测试失败，执行器有活动任务。
- Verification：BDD→RED→GREEN→REGRESSION；真实临时Git仓/文件/进程及持久回执；重启/超时/失败不丢记录；安装前后历史一致；本任务工作区删除且运行路径稳定。
- Forbidden action：不复用旧发布worktree、不纳入未提交源码、不跳过备份或完整合同、不把清理pending标completed、不重复删除、不停止其他任务、不热换运行源码。
- Evidence：本目录execution-log.md、设计与测试/性能/安装/清理回执；私密配置和历史原件保留受保护目录。
