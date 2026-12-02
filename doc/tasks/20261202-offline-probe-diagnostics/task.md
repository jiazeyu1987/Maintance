# 离线校验超时诊断日志

## Current Status
completed

## Goal
用户要求以后能够分析校验超时原因。在离线镜像校验的启动、退出等待、报告校验与清理边界持久记录身份、时间线和失败现场；防止临时目录清理后失去证据。

## Milestones
- [x] 核对当前实现、日志安全边界和并发运行状态，建立独立维护worktree。
- [x] BDD场景与失败测试RED。
- [x] 最小正式实现GREEN，相关回归与真实离线容器验证。
- [x] 提交实现、融合并验证，完成自有worktree清理和生效范围说明。

## Expected Verification
验证启动超时、等待超时、异常退出、无效/缺失报告、诊断自身失败及清理失败均保留原失败；日志绑定job/tag/image/container；无网络/无凭据真实镜像正常路径和受控超时路径；日志不泄漏凭据，采集有时间/大小边界。

## 设计约束检查
- 是否引入 fallback/降级/吞异常：否。诊断采集失败需明确记录且不能掩盖原失败，不把失败转成功。
- 是否从根因和长期维护角度解决：是。修复证据生命周期与阶段可观测性，不依赖事后人工翻找已轮转宿主日志。
- 是否存在临时补丁或绕过：否。不延长现行业务校验预算，不重试或跳过校验。

## 经验门禁
- Trigger：离线校验超时诊断增强；Preflight check：按experience-index命中release-agent-checklist的Spug构建产物与安全清理门禁、worktree-memory及powershell-memory；Blocker：原发布任务活动时不得覆盖共享执行器或重启；Verification：独立worktree的RED/GREEN/REGRESSION与真实无网络容器验证；Forbidden action：修改旧失败历史、输出原始凭据、停止无关进程、以mock代替真实集成验收；Evidence：execution-log.md。
- 前序自有任务20261202-release-delay-review已completed。原发布聊天属于其他并发任务，不接管或发送指令。
- UTF-8显式读写，提交只包含本任务文件；执行高风险融合/清理前记录experience-preflight。
- 构建/验证采用任务隔离worktree；不修改主应用或远端环境；不改变现行启动120秒/退出等待45秒的边界。

## Worktree
路径：C:/SpugHandoff/release/maint-probe-diagnostics-20261202；分支codex/offline-probe-diagnostics-20261202；起点f8504ac4430ed9226b46205e07ffcd637914f07c。应用原生创建因git config discovery超时失败、无对应登记；改用标准git worktree add完整检出，初始status干净。没有主应用构建命令，仅维护代码验证。

## Verification
最终代码57项单元/回归通过。真实既有镜像的Boot CLI正常退出3；实际Java程序等待超过45秒时获取线程栈，主线程TIMED_WAITING且定位TimeoutProbe.main，敏感哨兵未保留，自有容器均精确删除。真实原件私存于C:/SpugHandoff/release/private/offline-probe-diagnostics-20261202/final/；脱敏结果见docker-verification.json。
实现提交5f1708cd37f81d11a13ce3353ac6a4f8b3951233已快进融合int_main；融合后在相同提交的独立worktree重新运行57项测试，PASS（5.605秒）。开发worktree已通过正式清理器删除，5482受控文件核验、Git exit0、登记和物理目录均不存在。

## Activation
已安装生效：执行器PID70704/create1796210797.1759722，在原稳定路径以原参数和环境启动，认证identity通过。两文件SHA与5f1708c一致，私密配置及SQLite payload逐字节保持，其余544文件不变；从隔离worktree加载已安装的实际模块，13项针对测试零失败/零跳过通过。首次PowerShell5模块错误及恢复记录保留；明确使用已验证PowerShell7完成安装，没有修改全局策略。

初次JOB-de001b6889仍running时未安装，10:54:24 UTC后已终态failed且无running/queued才准入；此任务不改变原发布结论。安装专用worktree C:/SpugHandoff/release/maint-probe-log-install-20261202（detached 5f1708c）没有新提交，已通过正式清理器删除，登记和物理目录均不存在。两个自有worktree全部清理，稳定执行器不依赖临时目录，无剩余阻塞。

## Result
后续离线镜像校验会在任务日志写出持久诊断JSON路径，记录身份、分阶段耗时、Docker命令输出、容器退出/OOM状态及可获取的Java线程栈。临时探针清理不删除证据；采集失败、截断、证据写失败和清理失败显式暴露。此变更提升后续取证能力，不把旧超时未知根因追认成已查明。
