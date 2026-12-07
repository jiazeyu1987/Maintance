# 清理续办实现记录

范围：仅本地隔离工作区中的清理器、调用层和测试，不操作服务器或运行执行器。

设计：保持归属、未知文件、链接与消费者门禁；先持久化启动意图和进程身份，超时不杀进程、不重发删除。活动删除不遍历 checkout。重启后没有退出回执的残留明确阻断；双不存在才可确认完成。无 fallback、吞异常或安全检查绕过。

BDD: Given 已验证自有 checkout，When Git 删除超过等待窗口，Then 持久保存 pending 身份且重试不重复启动。
BDD: Given 删除进程仍活动或 PID 被复用，When 续办，Then 保持目标不变并分别返回 pending 或 blocker。
BDD: Given 删除已结束，When Git 注册和物理目录均不存在，Then 补记成功；未知残留继续保留。

GREEN: experience-preflight -> PASS；工作区归属已由主任务核验，读取 worktree-memory，验证仅使用测试创建的独立临时 Git 仓库，Python -B，禁止停止其他进程。

RED: `python -X utf8 -B -m unittest test_cleanup_resume.CleanupResumeTest.test_pending_operation_resumes_without_second_launch` -> FAIL，缺少 CleanupPending（真实临时 Git checkout）。

实现：采用独立 cleanup_worker.py，Windows Job Object 覆盖 worker 和所有 Git 后代；仅 ActiveProcesses=1 后原子写退出回执。启动前保存 intent，再保存 PID/createTime，最后写 permit；任何持久化失败不授权删除。路径级独占 claim 防止另一进程在 Git 尚未启动时重复派发。操作文档位于 buildWorktreeRoot/.cleanup-operations，绑定 token/repo/path/commit，保留审计证据，不能当缓存自动清除。等待超时只抛 CleanupPending，封包和 pending 证据保留。

GREEN: 两个新增真实 Git 场景（pending 续办、保存失败）2/2 PASS。
REGRESSION: `python -X utf8 -B -m unittest test_build_worktree_cleanup test_cleanup_resume` -> 29/29 PASS（包含继承重复场景），98.598s。
REGRESSION: `python -X utf8 -B -m unittest test_cleanup_resume.CleanupResumeTest.test_worker_job_waits_for_real_descendant test_cleanup_resume.CleanupResumeTest.test_pid_reuse_and_receipt_mismatch_preserve_checkout test_integration_worktree_cleanup test_nas_package_retry` -> 31/31 PASS，70.580s。
GREEN: `test_cleanup_resume.CleanupResumeTest.test_sealed_package_keeps_pending_operation` -> PASS，1.656s。

边界：持久 worker 当前明确限定 Windows；其他平台没有等价后代屏障时阻断，不偷偷退回不可靠进程轮询。worker 无回执且有残留时必须调查；双不存在可补结论。claim 在故障后保留，禁止生成第二操作覆盖。未改服务器/运行执行器，未提交；主任务负责整体资源闭包、集成与收尾。
