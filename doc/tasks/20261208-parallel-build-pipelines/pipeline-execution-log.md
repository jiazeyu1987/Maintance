# 两角色构建流水实现证据

- 范围：仅本任务 worktree 内构建流水、角色上下文与针对性单元/合同测试；不执行服务器操作或真实业务构建。
- BDD: 独立推进 -> Given 前后端两个分支，When 前端编译仍在运行而后端完成编译，Then 后端镜像可以开始，最终成功合流后才允许统一校验封包。
- BDD: 失败合流 -> Given 两个分支均已启动，When 任一阶段失败，Then 禁止后续新阶段，等待已运行阶段结束后传播全部异常，不清理仍在使用的源码。
- BDD: 持久化故障 -> Given 阶段保存失败，When 调度阶段，Then 对外失败且不启动该阶段，不吞状态保存异常。
- BDD: 资源与身份 -> Given 固定源提交，When 启动测试服准备和构建分支，Then 资源门禁与唯一 release-info 已先完成，各命令使用通过门禁的资源配置。
- 设计：独立角色上下文、统一线程生命周期管理、锁内持久化状态；不引入降级、吞异常或临时绕过。

## TDD

- RED: `Python312/python.exe -X utf8 -B -m unittest test_build_pipelines` -> FAIL，缺少 build_pipelines 模块。
- GREEN: `Python312/python.exe -X utf8 -B -m unittest test_build_pipelines test_build_stages` -> PASS，初轮 11 项；真实线程事件验证后端镜像不等待前端编译、失败等待已运行任务、双错误传播、单镜像槽取消复查、线程启动失败合流、锁内持久化。
- RED: `... -m unittest test_build_stages.BuildStageTests.test_action_and_terminal_persistence_failure_both_survive` -> FAIL，编译异常被终态持久化异常替代。
- GREEN: `... -m unittest test_build_pipelines test_build_stages` -> PASS，12 项；阶段异常和持久化异常使用异常组一起传播。
- 资源合同调整：Docker buildx 的 COPY 层不能声称受 RUN 资源参数硬限制；固定单镜像槽，两个编译分支独立推进，镜像制作只受同一槽竞争。启动测试服准备前调用资源容量准入，Maven/Node 环境使用已验证预算。
- 集成实现：release-info 在线程启动前生成一次；每角色复制自己的上下文；线程合流成功后才运行冻结源检查、镜像身份/后端合同校验、统一导出与封包。
- REGRESSION: `Python312/python.exe -X utf8 -B -m unittest test_build_pipelines test_build_stages test_build_pipeline_integration test_build_recurrence_guards test_intruoyi_build test_release_info_changes` -> PASS，50 项，15.739 秒。覆盖正式 build 编排：资源拒绝不启动 preparation/编译、单次冻结身份与环境预算进入真实调用参数、编译失败不进入镜像校验/导出/清理、原后端制品门禁仍在封包前执行。
- 持久化收口：并发期后端制品证明、导出空间证据、sealedPackage 与 packages 登记全部 mutation+save 置于 executor.lock；慢磁盘检查保持锁外。
- Maven 工作目录固定到冻结 worktree/IntRuoyiBackend，禁止从执行器安装目录隐式拾取源码或 Maven 配置。
- 子进程所有权由独立 build_processes 模块接入；review 子任务验证超时、日志保存异常和正常父进程退出后的后代收口，且 windows-service 使用显式 pythonExecutable。流水 helper 必须等全部线程结束后才传播失败。
- `git diff --check` -> PASS。此子任务未提交、未合并、未操作服务器；融合及最终收口由父任务负责。
