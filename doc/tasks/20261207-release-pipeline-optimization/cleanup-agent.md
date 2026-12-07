# 清理生命周期子任务

## Current Status
ready_for_closeout — SCM stop 观察失败保护已完成并验证，全部停止编辑，交由主任务集成收口。未提交或安装。

## 目标与设计约束
封存包仍先完成全部来源、未知文件、提交和归属核验。仅已验证的持久删除操作允许独立 pending 收尾；包可继续 NAS 登记和部署，任务不能因此 completed。重启仅观察原 worker / receipt，不重复发起删除。
是否引入 fallback/降级/吞异常：否。是否从根因和长期维护角度解决：是。是否存在临时补丁或绕过：否。

## 经验门禁
- Trigger：发布临时 worktree 清理与执行器生命周期重构。
- Preflight check：沿用主任务已记录发布、worktree、容量与 PowerShell 门禁；使用指定隔离 worktree 和固定 UTF-8 Python -B，保留所有历史失败。
- Blocker：未知文件、未知 worker 身份、包摘要或 request 不匹配、持久化失败、清理失败均拒绝候选放行；未删除不能完成任务。
- Verification：真实临时 Git 仓、文件及子进程；重启原操作续查；API 锁不被文件/Git 读取阻塞；UI 状态明确。
- Forbidden action：不跳过完整扫描、不重复删除、不操作其它任务或线上执行器、不伪造服务测试成功。
- Evidence：本文件与主任务 execution-log.md。

## BDD 与验证记录
- BDD: verified pending -> Given 已封存且完整来源核验通过的工作区，When 删除尚未结束，Then build 可继续但 closeout 保持 pending；摘要绑定 releaseTag、commit、packageSha256、manifestSha256 和原 request。
- BDD: unknown ownership -> Given 未核验 pending 或未知文件，When 续查或提交候选，Then blocked 且保存原因，不删除、不放行。
- BDD: restart -> Given 已启动持久 worker 和原 receipt，When 新执行器加载，Then 只观察同一 PID/createTime/token，不发起第二次删除。
- BDD: API responsiveness -> Given 文件/receipt 观察等待，When snapshot 需要状态锁，Then 可立即读取既有状态。
- BDD: observer failure -> Given 协调器异常，When 后台循环结束，Then 持久记录 blocked，线程退出且不静默放行。
- BDD: process isolation -> Given 真实清理子进程及其它真实子进程，When Tracker 记录任务，Then 只排除身份相符的清理 worker，保留其它进程。
- BDD: UI -> Given succeeded 包仍 pending/blocked，When 显示日志，Then 橙色待收尾/红色收尾受阻；NAS failed 不宣称包就绪。
- RED: 初始 test_build_cleanup_state 定向测试 -> FAIL，ModuleNotFoundError: build_cleanup_state（新接口未实现）。
- GREEN: 固定 Python -X utf8 -B -m unittest test_build_cleanup_state test_cleanup_resume -> PASS，44 tests / 108.262 s。
- REGRESSION: test_build_cleanup_state test_nas_package_retry test_intruoyi_build -> PASS，56 tests / 57.381 s。
- REGRESSION: test_build_cleanup_state test_cleanup_resume test_nas_package_retry test_intruoyi_flow -> PASS，73 tests / 107.961 s。
- GREEN: BuildCleanupProcessTest 与 test_receipt_observation_does_not_hold_state_lock -> PASS，3 tests / 4.300 s；真实进程自然结束，未停止其它任务。
- GREEN: Node test_ui_remote.cjs -> PASS，包含 pending/blocked badge 与失败 NAS 不误报。
- BLOCKER: test_intruoyi_flow test_manage_executor_service -> 15 flow tests PASS，service 模块导入因固定 Python 缺少 win32api 失败（16 tests / 1 error）；不把此运行算全套通过，不安装依赖。

## 实施归属
build_cleanup_state.py、新测试、intruoyi_executor.py 生命周期/门禁/snapshot、local_processes.py 精确排除、executor_service.py 和 executor.py 关闭钩子、intruoyi_build.py 仅清理尾部与调用、ui/app.js 日志显示与 test_ui_remote.cjs。build_worktree_cleanup.py 仅新增 sourceVerified 证明，扫描实现由主代理维护。编译/context 优化由另一代理维护。

## 最后一轮审查修正
- BDD: Given SCM stop 已进入 draining 且进程观察抛 AccessDenied/未知错误，When 检查能否退出，Then 返回未就绪、保持 draining、仅记录一次可见且脱敏的错误，不能进入外层退出 finally 杀活 worker。
- BDD: Given blocked worker 仍存活，When Windows SCM 正常停止或下一任务 Tracker 启动，Then 按原 PID/createTime 等待并排除，不因 blocked 状态取消归属；PID 重用绝不排除。
- BDD: Given pending closeout，When accept-backup 请求最终完成，Then 拒绝；其它合法同包部署仍可继续。
- BDD: Given 只有 jobId 的远端恢复请求且原包 closeout blocked，When submit/resolve retry，Then 在远端续接前拒绝；仅原 build 的本地清理/NAS 恢复豁免。
- RED: 两项新测试 -> ImportError service_shutdown_ready / require_closed 参数缺失，符合接口尚未实现。
- RED: jobId-only resolve-task 入口测试 -> ValueError not raised，证明旧豁免可绕过门禁；补充 fixture 后取得精确业务失败。
- GREEN: BuildCleanupProcessTest + test_intruoyi_flow + test_nas_package_retry -> PASS，31 tests / 5.261 s，固定 Python -X utf8 -B。
- 修复 coordinator idle 退出交接竞态：首次创建后常驻，到 close 显式停止；context 与 Tracker 使用嵌套 finally，线程创建失败也不跳过清理，并持久保存 observer failure。
- snapshot 实际方法测试核 buildCloseouts 的 pending/completed=false，不触发 reconcile；锁占用测试核文件观察不会持有状态锁。
- service_shutdown_ready 为 build_cleanup_state.py 的可移植停止判定，已用真实本任务子进程验证。SCM 入口仅连接该函数，实际服务集成未验证（固定运行时缺 win32api；当前实际安装为 console）。console 仅关闭 observer/HTTP/进程锁，不宣称等待删除，也不阻止用户中断。
- 收尾结果写入/checkpoint/save 均在 executor.lock 内；完整扫描、worker 和 Git 观察在锁外。
- REGRESSION: test_build_cleanup_state test_cleanup_resume test_nas_package_retry test_intruoyi_flow -> PASS，80 tests / 118.393 s；Node test_ui_remote.cjs 最新 PASS。
- 最后审查去除无锁兼容路径，正式 executor 必须提供 RLock；修正两个真实清理 fixture。candidate gate 先按 releaseTag/cleanup 筛选再 deepcopy，避免复制全部历史。
- GREEN: test_cleanup_resume.CleanupResumeTest.test_sealed_package_keeps_pending_operation、test_build_worktree_cleanup.BuildWorktreeCleanupTest.test_sealed_cleanup_can_resume_after_physical_removal_before_success_save、test_build_cleanup_state.BuildCleanupStateTest.test_valid_deferred_cleanup_does_not_raise_pending、test_build_cleanup_state.BuildCleanupProcessTest -> PASS，10 tests / 10.453 s，固定 Python -X utf8 -B；git diff --check PASS。
- 新增运行时冻结/安装模块仅 build_cleanup_state.py；其余新 build_stages.py 由其它子任务维护。所有本子任务 Python 测试调用均使用 -X utf8 -B。
- SCM 补强 RED: 两个 observe_service_shutdown 测试 -> FAIL，ImportError（缺少正式停止观察门禁）。
- SCM 补强 GREEN: 两项异常/持久化失败测试及原真实 blocked worker 停止测试 -> PASS，3 tests / 0.848 s，固定 Python -X utf8 -B。
- SCM 停止入口改用 observe_service_shutdown：观察错误保持 draining/返回未就绪，serviceStopErrors 保存一次按异常类型去重的脱敏记录，服务 stderr 同步可见。持久化/日志写入错误也在内存状态显式标记并触发 persistence_failed，均不会因此进入 kill-on-close；正常观察恢复后才可退出。没有新增运行时文件、安装清单无需扩展；实际 SCM 集成仍不宣称已验。

## 隔离记录
工作区 C:/SpugHandoff/release/pipeline-20261207。目标提交、创建和最终删除由主任务统一登记；本子任务未创建提交、未融合、未删除工作区、未安装或发布。以上为本机逻辑/真实文件进程验证，不宣称浏览器 E2E 或线上验收。
