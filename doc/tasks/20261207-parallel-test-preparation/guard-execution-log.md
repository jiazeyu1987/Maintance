# 持久准备预约门禁验证

范围：operation_journal.py、service_recovery.py、test_preparation_guard.py、test_preparation_guard_linux.py。仅独立 worktree 本机修改，没有服务器操作。

BDD: 准备预约持续保护 -> Given 测试服准备持久预约仍有效，When 原远端进程退出并释放 flock，Then 无关发布与自动恢复仍被阻断；准确绑定的后续阶段可继续且不改原预约。
BDD: 精确接续 -> Given 完整 buildJobId/releaseTag/gitCommit 绑定，When 后续部署或取消提交，Then 只允许准确准备身份和原任务关联；已登记 deploymentJobId 后其他部署任务禁止接管。
BDD: 原件损坏 -> Given 非法、过大、硬链接或符号链接预约，When 读取，Then fail closed，不删除原件或当作无预约。

RED: Python 3.12 -X utf8 -B -m unittest test_preparation_guard -> FAIL，11项场景，19个含subtest错误，原模块缺少guard_test_preparation/require_no_test_preparation，符合新增行为缺失。
实现：公共flock取得后读取并核验持久预约；默认阻止变更，严格白名单放行只读、准确绑定准备/发布/恢复；service_recovery在保护锁取得后及实际重启前再次检查预约。
GREEN前发现Windows path.stat与fstat的ctime具有不同语义，实测同inode、size、mtime、nlink、mode一致但ctime不同。修正为Windows各通道前后独立比较，Linux保留四方ctime相等；不使用重试掩盖漂移。
GREEN: C:/Users/D01021/Documents/spug-handoff-work-20261030/runtime/Python312-3.12.14/python.exe -X utf8 -B -m unittest test_preparation_guard -> PASS，11 tests，0 skipped。
REGRESSION: docker run --rm --network none --mount type=bind,source=C:/SpugHandoff/release/dev-parallel-test-1207/ops/spug/release-center,target=/src,readonly --workdir /src python:3.12-bookworm python -B -m unittest test_preparation_guard_linux -> PASS，25 tests，0 skipped。包括真实Linux子进程flock争用、worker终止后持久预约仍阻断、真正journal回执、符号链接拒绝；重复11项基础场景来自导入与继承测试类，25不是25项独立业务场景。
Docker首次info等待较长，后续有界20秒探测退出0且确认linux；使用已有python:3.12-bookworm镜像，仅本任务临时容器、只读源码挂载、无网络。

限制：本子任务未运行依赖真实MySQL/HTTP的整个test_service_recovery集成套件，未做远端部署验收；主任务仍须完整整合验证、部署模块依赖闭包及恢复状态机审查。

## 第二轮衔接审查与真实服务验证

- 核对dependencies只执行docker inspect/network inspect；prerequisite-resources prepared分支先完整verify后读容量/库存/网络；acceptance-check新分支完整verify后使用原backend配置生成网络信息，无业务写入。三者仅完整binding时允许，不放到无身份只读白名单。
- inspect-release-recovery及resume-test-deployment-tail仅完整binding且originalJobId等于已登记deploymentJobId准入。
- RED：新增资源预检及恢复检查2项失败，新增acceptance-check及resume-tail2项失败，均因旧guard拒绝新增已审查动作。
- GREEN：Windows test_preparation_guard 14项全部通过；Linux test_preparation_guard_linux 31次全部通过（含导入/继承重复基础场景），0 skip。
- 本机创建独立Docker网络/卷maint-prep-guard-1208，运行原test_service_recovery真实MySQL/HTTP完整套件中，终态后补记录。新增两个真实服务集成场景已在独立临时runner通过（88.006秒）：预约阻断arm/cycle并证明服务未重启；保护窗口中新预约使重启前复核阻断。测试只使用自有临时MySQL和Python HTTP容器。
- 独立审查发现并反馈主任务：accept-recovery应成功后释放预约；首次deploy需要原子登记deploymentJobId；登记过早会导致未bind失败不能取消/无恢复点的死角，需正式续办/取消合同，不能靠放松guard解决。

## 移动失败取消与完整回归

- 根据远端正式移动事务方案，abort准入在完整preparation之外要求originalJobId等于deploymentJobId，或逆向移动后保留的cancelledDeploymentJobId；无两者才允许原build身份。远端仍须证明moving-only、无迁移/替换、原文件哈希与唯一位置，guard不代替该证明。
- RED：新增已有deploymentJobId取消、新增cancelledDeploymentJobId恢复尾部各1项均因旧guard拒绝而失败；GREEN：Windows test_preparation_guard最终16项PASS，0 skip。上一轮Linux33次PASS，最终新增取消尾部Linux待复验。
- 完整真实回归原始结果：test_service_recovery + 当时test_preparation_guard_linux共55次，716.189秒，1失败。精确失败test_restart_budget_survives_daemon_restart_and_a_healthy_sample，预期LIMIT_REACHED实际STARTING。此用例模拟now按固定步长增加，而实际Docker restart时间来自实时时钟；当前怀疑真实启动时间超过模拟now导致startup grace分支，尚不将推断当已证明根因。保留原失败，已开始无并行测试的同一用例隔离复验。

- 隔离原失败复验：同一用例1项，72.113秒，FAIL；预期LIMIT_REACHED实际OUTCOME_UNKNOWN。没有修改断言或将重跑当成功。
- 基线对比：git show 045d1566:ops/spug/release-center/service_recovery.py 导出原字节到本任务临时baseline-service-recovery.py，以Docker额外只读bind覆盖运行器内同路径，仍运行当前未修改的原失败用例。setUpClass在创建MySQL容器POST时10秒超时，DOCKER_UNAVAILABLE，0 tests、exit1。基线用例未执行，不能声称已证明基线同样失败，也不能断言根因仅时钟。
- 失败精确定位：test_service_recovery.RecoveryIntegration.test_restart_budget_survives_daemon_restart_and_a_healthy_sample；当前文件assert约335行，service_recovery.py check_service先按实际StartedAt与传入now判断STARTING，Docker restart异常则保留OUTCOME_UNKNOWN。需主任务进一步定位本机Docker环境与测试时间模型。
- 清理：确认超时残留容器fd8e5b364747为maint-recovery-10591d769c-mysql、NetworkMode=maint-prep-guard-1208、Image=mysql:8.0.39、State=created；仅删除该自有容器。随后docker network rm maint-prep-guard-1208和docker volume rm maint-prep-guard-1208均退出0；所有成功runner使用--rm且已结束。临时baseline副本与git show原字节再次比对后精确unlink。未操作其他任务容器、网络、卷或源码。
- 当前结论：新增保护真实2项PASS、Windows guard最终16项PASS；旧完整回归存在上述未解除失败，不能标全部验证成功或提交收口。最终Linux纯guard复验单独运行，不启动MySQL。
- 最终Linux纯guard终态：同前述只读源码、--network none、python:3.12-bookworm命令，35次PASS，17.943秒，0 skip、exit0（含导入/继承重复基础场景）。无活动自有测试进程或残留测试资源；未提交，未标主任务completed。

基线重现命令（临时文件必须先从上述git show精确生成，运行后验证并删除）：

```powershell
docker network create maint-prep-guard-1208
docker volume create maint-prep-guard-1208
docker run --rm --name maint-prep-guard-baseline-1208 --network maint-prep-guard-1208 --mount type=bind,source=C:/SpugHandoff/release/dev-parallel-test-1207/ops,target=/src/ops,readonly --mount type=bind,source=C:/SpugHandoff/release/dev-parallel-test-1207/doc/tasks/20261207-parallel-test-preparation/baseline-service-recovery.py,target=/src/ops/spug/release-center/service_recovery.py,readonly --mount type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock --mount type=volume,source=maint-prep-guard-1208,target=/case --env RECOVERY_TEST_NETWORK=maint-prep-guard-1208 --env RECOVERY_TEST_VOLUME=maint-prep-guard-1208 --workdir /src/ops/spug/release-center python:3.12-bookworm python -B -m unittest test_service_recovery.RecoveryIntegration.test_restart_budget_survives_daemon_restart_and_a_healthy_sample
```
- BDD: claim前失败部署的取消 -> Given完整preparation且预约尚无deployment/cancelled owner，When取消job携带originalBuildJobId精确匹配原构建、originalJobId指向失败publish，Then允许远端继续严格核验；任何已有deployment/cancelled owner均仍要求originalJobId精确匹配。
- RED: Windows unittest test_preparation_guard -> 17项中新增test_cancel_before_deployment_claim_requires_explicit_build_identity在正确originalBuildJobId路径抛Test preparation cancellation owner differs，exit1；既有16项通过。
- GREEN: 添加claim前originalBuildJobId精确身份分支后Windows test_preparation_guard 17项PASS，7.599秒，0 skip；Linux只读源码、--network none、--rm运行test_preparation_guard_linux 37次PASS，23.578秒，0 skip（含基础类导入/继承重复执行）。新增测试同时证明已有deploymentJobId/cancelledDeploymentJobId不能借originalBuildJobId越过原部署身份检查。
- REGRESSION: 本轮仅重跑纯guard，无新增MySQL负载；git diff --check通过。此前service_recovery重启预算既有测试失败仍为主任务待定位阻塞，未提交、未标completed。

## 合并前接续：真实恢复回归阻塞

- BDD: Docker真实重启与测试时钟 -> Given真实容器StartedAt使用墙钟，When测试推进控制器观察时间并经历实际Docker耗时，Then观察时间不能落后于真实启动时间；预算仍跨进程重建和健康样本保留，不改LIMIT_REACHED断言。
- GREEN: experience-preflight -> PASS；任务已由root更新in_progress，复读experience-index与service-recovery、PowerShell门禁；仅本机自有Docker网络/卷/容器，不连接服务器、不动业务容器或生产代码、不提交融合。docker version正常且docker ps现有8个业务容器，只读核对后保持不动。
- RED: 原精确用例78.490秒FAIL，最终StartedAt不变断言失败（01:03:57.338→01:04:15.880 UTC）。只读核自有卷state：observedAt=1796691842.288，attempts=[1796691833.288,1796691842.288]，实际第二次StartedAt=1796691855.880，pendingRestart=true、OUTCOME_UNKNOWN；证实模拟观察时钟落后真实重启时间，且一次Docker restart未在10秒内确认。测试HTTP以PID1运行且未注册SIGTERM退出处理，停止需超时强杀；不修改生产超时/未知状态语义。
- 修时钟与SIGTERM后单项93.290秒仍FAIL，观察时间已晚于真实StartedAt，剩余OUTCOME_UNKNOWN不能归因于时钟。Docker /_ping真实2.8ms；独立自有network-none Python容器restart真实4.02秒（已精确删除）。新增测试适配器失败路径/耗时诊断后的单项48.548秒PASS，证明环境延迟有波动，不把一次重跑当根因修复。
- 主任务确认允许独立测试Docker API生命周期预算设有界30秒，生产Recovery默认超时与未知结果语义保持；测试适配器继续真实API调用、错误抛出并输出无凭据耗时证据。预算测试新增每阶段attempts/pending/HEALTHY断言，保留原LIMIT_REACHED与不再重启断言；完整回归继续覆盖未知结果不得重放。

本次完整真实套件命令（合并后从主工作区验证时只将source绝对路径替换为主工作区的ops；先确保同名测试网络/卷不存在，结束后核无残留自有容器再移除）：

```powershell
docker network create maint-recovery-regression-1208
docker volume create maint-recovery-regression-1208
docker run --rm --name maint-recovery-regression-runner-1208 --network maint-recovery-regression-1208 --mount type=bind,source=C:/SpugHandoff/release/dev-parallel-test-1207/ops,target=/src/ops,readonly --mount type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock --mount type=volume,source=maint-recovery-regression-1208,target=/case --env RECOVERY_TEST_NETWORK=maint-recovery-regression-1208 --env RECOVERY_TEST_VOLUME=maint-recovery-regression-1208 --workdir /src/ops/spug/release-center python:3.12-bookworm python -B -m unittest -v test_service_recovery
docker ps -a --filter network=maint-recovery-regression-1208 --format '{{.ID}} {{.Names}} {{.Status}}'
docker network rm maint-recovery-regression-1208
docker volume rm maint-recovery-regression-1208
```

- GREEN / REGRESSION: 在已合入主线2db8d911的最终任务树上执行上述完整真实test_service_recovery：28项PASS，550.411秒，0 skip，exit0。原重启预算用例与新增阶段断言全部通过；真实restart确认耗时2.784～3.802秒。本次观察不证明Docker所有生命周期始终小于10秒；30秒仅属隔离测试适配器预算，生产代码未调整。
- 覆盖：真实MySQL只读围栏、发布/备份锁、持久准备预约及重启前复核、原容器身份、启动宽限、重启预算跨进程与健康样本、真实HTTP通知与CLI、时间回退、未知重启结果不重放均通过。前述失败证据保留，不再作为当前未解除阻塞。
- 清理验证：docker ps -a --filter network=maint-recovery-regression-1208无输出，network inspect Containers={}；精确docker network rm及volume rm均exit0。隔离生命周期探针14d9d4bf59f7（maint-recovery-lifecycle-1208）此前已核身份后删除；所有runner均--rm结束，无自有活动测试资源。没有操作业务容器、服务器或生产代码；不自行提交/融合，由root继续收口。
