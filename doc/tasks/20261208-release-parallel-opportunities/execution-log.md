# 执行记录
用户询问还有哪些地方适合类似并行优化。本任务仅源码和历史耗时评估，未启动构建、未改程序、未操作服务器。
前序任务completed；先任务文档，再读取release-backup-restore、test-build-preparation，核对intruoyi_build.py、intruoyi_runtime.py、intruoyi_recovery_agent.py和既有release-timings.json。
验证：当前编译、镜像制作、NAS归档/测试暂存、DB/附件备份均存在串行阶段；已有封包后异步worktree删除。备份统一停写、迁移/开放顺序不能靠并行绕开。
结论：优先前后端构建分支及分支内流水执行，其次封包后双目的传输；正式预分发只在相应授权范围、完整摘要/空间/目标隔离合同下实现；备份内部并行须测I/O且可能不缩短新的整体关键路径。NAS和remote-deploy需细分计时后再量化。无新增实现，全部结论是候选方案。
2026-12-08 release-parallel-opportunities：已完成当前发布源码与历史耗时评估，建议优先构建分支流水并行，其次封包后归档/暂存并行；未实施代码或操作服务器。证据doc/tasks/20261208-release-parallel-opportunities/。
