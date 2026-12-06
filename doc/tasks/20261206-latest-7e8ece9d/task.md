# 最新 int_main 测试及正式同包发布
## Current Status
completed — 193958/7e8同包测试及正式晋级、开放、运行态/契约/各9页面通过，两服原调度恢复。本任务临时工作区已删除，稳定执行器未变；最终记录已准备选择性提交。
## 目标与里程碑
1. 核对远端最新源码、前次完成状态、服务器基线、锁与恢复依据。
2. 新建本次专用临时发布worktree；仅以目标已提交内容验证、构建。
3. 同一releaseTag先测试发布及真实页面验收，通过后晋级正式并开放，恢复原调度。
4. ready_for_closeout后清理本任务工作区、恢复稳定控制台并提交最终记录。
## 里程碑结果
- 已完成：int_main更新至7e8ece9dcf3fd00a200ac2cd49936a9efde3aee9；13文件增量，原93项未提交/未跟踪文件内容保持。
- 已完成：隔离提交绑定后端24项、前端12项回归，固定包193958构建和正式续办登记；无新增SQL。
- 已完成：测试JOB-6264102365、正式晋级JOB-ab4bdfa700、正式开放JOB-98424bb69a均成功；两服运行态/契约/各9页面通过，原调度8/7项恢复。
- 已完成：本任务应用及维护worktree均删除并注销；无新提交无需合回。稳定执行器保持原PID/路径，未启动本地前后端。最终任务记录选择性提交。
## 本次隔离工作区
- C:/SpugHandoff/release/app-latest-7e8ece9d：目标7e8ece9dcf3fd00a200ac2cd49936a9efde3aee9，无新提交，无需合回int_main。
- C:/SpugHandoff/release/mt-latest-7e8ece9d：目标a2e0e08a5228d1793dd94e0c89b6165a4a5998ee，无新提交，无需合回int_main。
- 构建命令入口submit-build.py的正式build-release请求，执行器新建build/2026-12-06-19-39-58；该构建worktree已删除并注销。
- 验证命令：validate-candidate.py、verify-release.py test/prod、实际menu-page-check.cjs与scheduler-control.cjs；详细命令和回执见execution-log.md、final-validation.json及最终发布证明。
- 清理命令：closeout-worktrees.py；目标/归属/文件字节核验后执行正式删除器，最终两个*-cleanup.json均passed，registeredAfter=false、physicalPathExists=false。
## 预期验证
operation SUCCESS、manifest、env IMAGE_TAG、实际双镜像、backend UP、frontend200，迁移与数据库契约、真实页面及版本变更说明；只涉及58和57。
## 设计约束检查
- 是否引入 fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，沿用正式发布及隔离构建机制。
- 是否存在临时补丁或绕过：否。
## 经验门禁
- Trigger：远端新提交需先测试后同包正式。
- Preflight check：读取经验索引命中发布、服务器、登录、worktree及PowerShell门禁；核源码已提交输入、增量迁移、任务锁、真实版本及恢复依据。
- Blocker：未知并发、版本漂移、缺迁移、验证失败、恢复或页面证据不足。
- Verification：同包阶段回执与独立运行态、真实页面；原调度恢复；新提交合回及工作区删除证据。
- Forbidden action：不复用旧工作区、不混包、不纳入未提交文件、不改旧失败历史、不操作59或删除NAS/其他任务资源。
- Evidence：execution-log.md、任务脱敏摘要及受保护目录原件。
