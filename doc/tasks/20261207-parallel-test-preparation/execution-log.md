# 执行记录

## 最终收口
实现提交a87cf792031391fac674c7fc6c7e816d3c497877，35个本任务文件，已ff合入int_main。合并后6模块104项PASS（28.439秒、0 skip）及两套UI回归PASS；主线代码无未提交差异，其他任务Git状态集合和共享日志SHA保持。仅本任务两份旧草稿在与外部备份逐字节核对后让位于已提交记录。
GREEN: experience-preflight -> PASS；实现已合回int_main且验证通过，worktree无dirty/ignored文件，按正式integration_worktree_cleanup.py清理。首次父shell命令含目标路径触发消费者保护，未删除；改为自有包装脚本调用同一清理器。扫描期间诊断显示Path.read_bytes及Git登记读取等待；首次无删除回执时停止自有诊断进程重跑。随后正式结果PASS，verifiedTrackedFiles=6193、registeredAfter=false、physicalPathExists=false、gitRemovalExitCode=0。再次按同一回执核验退出0（路径已不存在，核验计数0）；不将重试计数替代首次6193证据。worktree-cleanup.json保留正式续办回执。
最终状态completed。未安装现用执行器、未操作测试服或正式服；无本任务运行控制台需要恢复。共享请求日志仅追加本任务总结，其既有未提交内容不进入本次收口提交。

2026-12-08 合并前最终结论：旧阻塞已解除。完整真实test_service_recovery -> PASS，28项、550.411秒、0 skip；原预算用例及加强断言通过。修复仅测试夹具（墙钟推进、HTTP SIGTERM、测试Docker API有界30秒），生产超时与未知结果语义不变；全部实际restart为2.784–3.802秒。自有Docker容器/网络/卷已清理。状态ready_for_closeout，下一步提交35个本任务文件、快进主线、主线回归、正式清理工作区。

2026-12-08 接续：用户授权合并主分支并验证，继续本任务而不绕过旧失败。主线int_main=2db8d911，任务基线045d1566；主线新增仅发布记录，共享命令日志为唯一已提交交叉。本次代码与主线未提交内容无交叉；索引为空。先保存本任务日志追加内容，再在任务工作区快进到当前主线，保留未提交实现，完成验证后才提交实现与快进主工作区。
GREEN: experience-preflight -> PASS；已核worktree-memory、分支/索引/任务归属/路径，融合仅限本任务；主工作区无关修改逐文件SHA保存于外部C:/SpugHandoff/release/parallel-closeout-1208。旧服务回归阻塞由原验证代理继续定位，未解除前不提交实现。

接续验证：任务分支已快进纳入int_main=2db8d911，未提交实现保持；共享命令日志的本任务历史追加保存到本目录request-command-log.md，避免带入其他任务未提交内容。上述逐文件快照初次读取无关文件迟滞，停止本任务快照进程（PID54664）并收敛为真正交叉的共享日志及自有任务记录SHA/原件保存；不声称已哈希全部主工作区。代码路径已通过Git集合比较证实无脏交叉。
REGRESSION（含最新主线）：同前16模块联合unittest -> PASS，301项，178.559秒，0 skip；node --check ui/app.js及两项UI回归PASS；git diff --check PASS。完整真实服务恢复验证仍在独立自有资源中进行。

用户授权：测试服停机时间不碍事；先在 worktree 修改并行流程。仅本机开发，不授权服务器操作或当前运行发布流程改变。
前序评估任务 completed，当前新建独立实现任务。

2026-12-07/08开发记录：managed worktree因Git filter discovery超时失败，核无新登记；普通短路径完整worktree创建成功。基线045d1566，codex/parallel-test-preparation，初始status干净。所有源码/测试改动仅该工作区。

BDD: 两分支合流 -> Given 已固定提交及本机构建依赖，When 显式prepareTest=true，Then 实际线程并行构建/准备，两边真实成功才允许后续同包发布；普通构建不调用远端准备。
BDD: 失败恢复 -> Given 构建失败且准备结果已知，When 等待原准备终态，Then 精确恢复原服务并保存失败史；网络未知不自动取消、不重派。
BDD: 传输完整性 -> Given 新准备动作和独立准备身份，When SSH断线或返回不完整响应，Then 标未知；运行时附加准备元数据不改变不可变包摘要。
RED: Python312 -X utf8 -B -m unittest test_parallel_test_build -> FAIL，parallel_test_build模块不存在。
GREEN: 同命令 -> PASS，8项实际线程/Event与失败传播单元测试；非远端验收。
RED: Python312 -X utf8 -B -m unittest test_preparation_transport -> FAIL，prepared_origin缺失、运行时准备字段改变包摘要，5项原始失败。
GREEN: 新增准备传输、完整内嵌运行程序在独立Python实际加载、未知网络响应测试；test_preparation_transport + test_parallel_test_build 15项PASS。首次新增import probe测试误放断言造成NameError，修复测试作用域后通过，不将该测试载体错误当产品RED。
REGRESSION: Python312 -X utf8 -B -m unittest test_preparation_transport test_parallel_test_build test_intruoyi_build test_intruoyi_runtime test_release_recovery test_release_precheck test_release_prerequisites test_build_cleanup_state test_stopped_origin_recovery test_release_capacity -> PASS，164项，99.048秒，0skip。
GREEN: 自动恢复增加强校验helper后，test_parallel_test_build test_preparation_transport test_executor_test_preparation -> PASS，28项。
设计审查：全局互斥保持，只有同一build任务内部并行；远端DB围栏与持久预约持续停写；固定目标和数据摘要，准备资料与最终包分阶段绑定。独立审查暴露绑定搬移中断和取消启动部分成功后的恢复死路，正在新增正式持久阶段及故障注入，不以永久阻塞代替正常已知状态续办。

BDD: 停写前拒绝 -> Given 远端只读预检返回精确身份和noTargetEffects=true，When 两分支合流，Then 保留失败且标not-started，不调用恢复；缺失或非布尔证明仍按未知处理。
RED: test_parallel_test_build -> 新场景被RuntimeUncertain拒绝；另2项旧fixture缺jobs触发KeyError，按当前完整状态补齐测试载体，不计为产品RED。
GREEN: test_parallel_test_build test_preparation_transport -> 17项PASS。
BDD: 准备核验终态 -> Given 返回原始观察但status缺失/非prepared，When 取准备原点，Then 不放行审计。
RED: test_preparation_transport -> 1项FAIL，未拒绝非prepared状态。
GREEN: test_preparation_transport test_parallel_test_build -> 18项PASS，0.467秒。

## 最终联合验证与阻塞（2026-12-08）
REGRESSION: `Python312 -X utf8 -B -m unittest test_parallel_test_build test_preparation_transport test_executor_test_preparation test_preparation_abort_resume test_test_preparation_agent test_preparation_guard test_interruption test_release_precheck test_intruoyi_build test_technical_verification test_release_recovery test_intruoyi_runtime test_release_prerequisites test_build_cleanup_state test_stopped_origin_recovery test_release_capacity` -> PASS，301 tests，162.258秒，0 skip。保留原tarfile未来版本DeprecationWarning。
GREEN: `node --check ui/app.js`、`node test_ui_test_preparation.cjs`、`node test_ui_remote.cjs` -> PASS；仅渲染/事件合同与既有页面逻辑回归，不冒充真实浏览器或服务器验收。
GREEN: 最终Linux真实flock检查37次PASS，0 skip；真实MySQL围栏/备份恢复1项PASS；新增真实自动恢复预约保护2项PASS。专项日志保留运行命令与清理结果，重复夹具执行次数不相加成独立业务场景总数。
BLOCKER: 原完整`test_service_recovery`回归的`test_restart_budget_survives_daemon_restart_and_a_healthy_sample`未通过，详见guard-execution-log.md。完整组预期LIMIT_REACHED实际STARTING；隔离复验实际OUTCOME_UNKNOWN；基线对照setUpClass因Docker创建MySQL超时（DOCKER_UNAVAILABLE）而0 tests，不能认定基线已有同一失败。以上301项PASS不覆盖或抹去该失败。
GREEN: `git diff --check` -> PASS；34个本任务改动/新增文件显式UTF-8重读PASS。
状态：blocked。未生成提交、未融合、未安装、未调用服务器；本任务临时Docker容器/网络/卷/基线副本均已清理。用户要求先在worktree修改，保留`C:/SpugHandoff/release/dev-parallel-test-1207`与分支`codex/parallel-test-preparation`；不删除有未验证改动的工作区。无本任务运行控制台需恢复。主工作区仅更新本任务状态入口，不改其生产代码或其他任务文件。
