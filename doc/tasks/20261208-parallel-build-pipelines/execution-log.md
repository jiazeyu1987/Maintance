# 执行记录
用户授权落实上一轮优先建议1、2；仅本地开发融合，不安装或发布。前序评估completed。
工作区C:/SpugHandoff/release/dev-parallel-build-1208，分支codex/parallel-build-pipelines，基线0593bf992aafd99aa1d3f739339bfab38b583efc；普通完整git worktree add，初始status干净；任务文档先在主目录建立再复制。
GREEN: experience-preflight -> PASS；已核worktree-memory、release-backup-restore、构建封包/删除和资源容量经验，固定已提交输入、全局任务互斥、统一包身份及失败不封包保持。按AGENTS重构要求采用子代理实现和独立审阅。
BDD: 分支流水 -> Given相同固定源码与资源预算通过，When构建启动，Then前后端真实并行，各自编译完成立即制作镜像，最终二者成功才统一校验封包。
BDD: 失败合流 -> Given一角色失败而另一角色仍运行，When失败传播，Then停止后续阶段且等待已启动任务结束，记录两边真实终态，不封包、不提前清理源码。
BDD: 资源门禁 -> Given预算缺失/不足或未知，When准备启动并行，Then明确失败，不静默改串行，不提前停止测试服。

## 状态锁与持久化
BDD: 快照一致性 -> Given另一分支持共享状态锁保存，When远端操作意图或主流程step发生，Then先等待锁，变更与保存位于同一临界区。
RED: test_preparation_transport.PreparationTransportTests.test_operation_intent_waits_for_state_snapshot_lock -> FAIL，Runtime不支持共享operation_lock。
RED: test_build_state_lock -> FAIL，step在快照锁持有期间已更改状态。
GREEN: python -X utf8 -B -m unittest test_build_state_lock test_preparation_transport test_parallel_test_build -> PASS，20项/0.561s。
Runtime构造接收执行器同一RLock，远端意图append+保存同锁；executor.step更新+日志同锁；准备启动后构建状态写入和包登记也按同锁保护。慢只读检查在锁外，不持状态锁等待编译/SSH。

## 实现范围与验收边界
采用双编译分支及单镜像名额；七项显式预算、JVM/Node堆上限、冻结Maven配置根和个人RC隔离。版本信息先冻结，两角色完整成功后再统一验镜像/导出/封包。分支失败禁止后续阶段，全部真实线程合流；构建命令Windows Job Object握手及后代清理，准备持久化异常仍等待原线程。
各子任务BDD/RED/GREEN见pipeline/resources/process/ui-execution-log.md。页面只复用既有样式，指定全局样式文件本机不存在，未重新设计。UI仅渲染合同测试，不是浏览器或服务器E2E。
进程测试只证明执行器子进程树结束，不声称Docker daemon内部构建已结束；超时保持失败且不自动重派。未进行真实应用构建、执行器安装、Linux新helper验收或业务发布，尚无实际提速百分比。
构建命令：本轮无真实发布构建，维护源码验证均在本任务独立worktree执行；实际业务构建仍由build-release创建专属冻结worktree。

## 联合回归
REGRESSION: `python -X utf8 -B -m unittest test_build_resources test_build_pipelines test_build_processes test_build_pipeline_integration test_build_recurrence_guards test_build_stages test_build_state_lock test_parallel_test_build test_preparation_transport test_executor_test_preparation test_preparation_abort_resume test_test_preparation_agent test_preparation_guard test_interruption test_release_precheck test_intruoyi_build test_technical_verification test_release_recovery test_intruoyi_runtime test_release_prerequisites test_build_cleanup_state test_stopped_origin_recovery test_release_capacity test_state_store_incremental` -> PASS，366项，147.558秒，0 skip。既有tarfile的Python3.14默认过滤变更警告保留。
REGRESSION: `node --check ui/app.js`、`node test_ui_build_pipelines.cjs`、`node test_ui_test_preparation.cjs`、`node test_ui_remote.cjs` -> 全部PASS。
审阅确认：全部后启动阶段受取消门禁控制，分支完结前不验证封包；Maven/Node资源环境透传；Windows服务使用已登记python.exe，不错误启动pythonservice.exe。状态ready_for_closeout，尚未提交/融合/删除。
扫描发现本任务嵌套Job测试的子Python缺少-B，产生一个ignored build_processes.pyc；测试启动参数已安排修正，缓存按worktree-memory完整派生/备份/融合门禁处理，不递归删除或放宽清理器。

子Python已补-B；后续定向process/integration/state-lock/transport 21项PASS（3.625秒）。缓存已完整证明与当前源代码编译一致并在仓库外保存原字节/SHA，仅待实现融合后删除；不构成实现测试失败或未知内容。
GREEN: experience-preflight -> PASS；融合前检查int_main仍为0593bf99、索引为空，32个预期文件与主工作区唯一交叉为本任务旧task.md草稿；其原字节及主工作区状态/共享请求日志SHA保存于C:/SpugHandoff/release/parallel-build-closeout-1208。不会提交或覆盖其他任务修改。融合后运行定向测试，正式清理必须再核自有路径/HEAD/已融合/消费者/ignored清单。

## 融合后验证与收尾
实现提交028c63989ec343affe9bd216304e983822b0d150（32个预期文件）已快进合入int_main。融合前后无关Git状态集合与共享日志SHA保持，自己的旧task.md草稿逐字节备份后让位于正式版本。
REGRESSION: 先核worktree HEAD=int_main=028c6398，主工作区32个相关路径无差异，再在该隔离worktree运行 `python -X utf8 -B -m unittest test_build_resources test_build_pipelines test_build_processes test_build_pipeline_integration test_build_recurrence_guards test_build_stages test_build_state_lock test_parallel_test_build test_preparation_transport test_executor_test_preparation test_build_cleanup_state test_state_store_incremental` -> PASS，137项，104.393秒，0 skip；三组UI测试再次PASS。主工作区未直接执行构建或验证。
GREEN: experience-preflight -> PASS；自有worktree实现已合入且融合结果验证通过，测试会话74937退出0；唯一ignored缓存按已保存原字节与完整编译派生证明精确收口后，再调用integration_worktree_cleanup.py。自有路径C:/SpugHandoff/release/dev-parallel-build-1208，保护根C:/SpugHandoff/release，目标提交028c63989ec343affe9bd216304e983822b0d150，分支codex/parallel-build-pipelines；不处理其他工作区或控制台。

最终缓存收口：备份、源码提交/融合、所有co_*字段与常量的完整编译比较及无消费者复核通过；只unlink一个已证实pyc，只在空目录时rmdir。marshal原始序列化因驻留/引用编码不同不逐字节等值，但完整代码属性与常量递归比较一致，该事实保留在generated-cache-proof.json。
GREEN: integration_worktree_cleanup.py（外置cleanup_owned.py调用正式入口，避免父shell命令行自身成为消费者）-> PASS，verifiedTrackedFiles=6215、gitRemovalExitCode=0、registeredAfter=false、physicalPathExists=false。最终结果见worktree-cleanup-result.json；worktree-cleanup.json保留删除启动的持久原回执，worktree-cleanup-output.txt保留正式输出，不用重跑覆盖原扫描结果。
最终状态completed；本任务产生新提交028c6398，已合回int_main并验证，临时worktree已删除。没有启动或改动运行控制台，无需恢复路径。未安装执行器、未真实构建或操作服务器，启用时需单独安装固定提交依赖并配置显式资源预算；NAS并行传输等其他候选优化未在本轮实现。
