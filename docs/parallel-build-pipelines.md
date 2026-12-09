# 前后端构建流水并行

同一 `build-release` 内，后端编译后进入后端镜像制作；前端安装依赖、编译后进入前端镜像制作。两角色使用同一已提交源码、releaseTag 和提前冻结的 release-info，分别准备独占 Docker 上下文。镜像制作只有一个名额，先完成编译的一侧可以立即使用，不等待另一侧编译。二者成功后统一验证镜像、导出、核对数据库合同、封包及保存 NAS。

启用 `prepareTest` 时，测试服准备仍与整个本地构建并行，准备预约与恢复责任遵循[构建时提前准备测试服](test-build-preparation.md)。资源准入在准备启动前完成；资源不满足不停止测试服。这里只改变调度，不跳过构建、迁移、产物或恢复校验。

## 显式资源配置

IntRuoyi 执行器私密配置新增 `parallelBuildResources`，以下七项均为必填正整数，单位除 CPU 数外均为 MiB。应根据项目和实际机器填写，不能直接把示例视作可用容量证明：

```json
{
  "parallelBuildResources": {
    "backendMaxHeapMiB": 4096,
    "frontendMaxHeapMiB": 8192,
    "branchOverheadMiB": 1024,
    "hostReserveMiB": 2048,
    "imageBuildMiB": 2048,
    "dockerReserveMiB": 1024,
    "minimumHostCpus": 2
  }
}
```

按用户 2026-12-09 的明确要求，取消宿主机可用内存最低门槛。两个堆上限、两份分支额外预算、一个镜像预算和宿主机余量之和仅作为观测预算记录（上述示例为 18432 MiB），不再因当前可用内存低于该值阻止构建。证据记录 `hostBudgetBytes`、实际 `hostAvailableBytes` 及 `hostMemoryAdmission=observe-only`；测量失败仍准确报错。宿主机 CPU 数须达到 `minimumHostCpus`，且配置不能少于 2。Docker 引擎通过 `docker info --format '{{json .}}'` 核对总内存至少覆盖镜像预算及 Docker 余量，同时确认 CPU 容量有效。Docker 总容量不是当前空闲容量，检查不承诺其他应用不会竞争资源。

后端通过 `MAVEN_OPTS` 设置 JVM 堆上限，前端安装和编译通过 `NODE_OPTIONS` 设置 Node 堆上限；继承环境中的冲突堆选项拒绝运行，不静默覆盖。这是堆限制与保守准入，不是整个进程 RSS 或 Docker daemon 的硬限制。不向 Docker build 传入不受支持的内存/CPU 参数。`localBuildSpaceBytes` 磁盘预算及导出前复查仍单独执行。

Maven 工作目录及配置根固定在冻结源码内，根目录/后端目录的 `.mvn/jvm.config` 若含冲突堆配置必须先消除。构建设置 `MAVEN_SKIP_RC=1`，个人 Maven RC 不参与发布输入；继承的 Maven 根目录不能指向其他位置。预算统一由上述显式配置提供。

## 生命周期与诊断

任一分支失败后不再调度新的阶段；已经启动的阶段等待真实结束，所有分支合流后才传播失败。构建命令使用独立进程所有权，超时、进程失败或调用者异常必须回收所属进程树。Windows 先绑定 Job Object，再通过握手放行实际命令，避免先启动后绑定的逃逸窗口。持久化失败也不能跳过已启动准备线程的合流。

进程树回收证据只覆盖执行器启动的命令及后代，不等同证明 Docker daemon 内部任务终止；Docker 超时后仍保留失败，不能自动重派构建。本轮已验证 Windows 实际子进程，未执行真实应用构建或 Linux 进程验收。

`buildPipelines.backend/frontend` 展示各自状态、阶段、镜像名额等待及起止时间；`buildTimings` 保存阶段耗时；`parallelBuildResources` 保存预算和测量证据，不记录完整环境变量。并发状态更新、运行操作意图和保存使用同一执行器锁。失败任务不可封包，不能静默退回串行或用部分成功充当完成。

## 执行门禁

- Trigger：安装或使用前后端流水并行，调整并发资源预算或构建进程管理。
- Preflight check：安装固定提交的完整依赖闭包，包括 `build_pipelines.py`、`build_resources.py`、`build_processes.py`、`build_stages.py`、构建入口、运行时/执行器、准备控制器及 UI；核实际运行 Python、psutil、Docker 引擎和七项预算，固定本次已提交源码与唯一任务身份。
- Blocker：预算缺失/非法、CPU 或 Docker 容量不足/未知、宿主内存测量无效、继承堆限制冲突、进程所有权无法建立、任一分支失败、状态无法持久化、未结束子任务或包身份不同。宿主可用内存低于观测预算不阻塞。真实构建失败仍停止后续封包，不自动重试或降级。
- Verification：从隔离 worktree 运行 `python -X utf8 -B -m unittest test_build_resources test_build_pipelines test_build_processes test_build_recurrence_guards test_build_stages test_parallel_test_build test_preparation_transport`；运行 `node test_ui_build_pipelines.cjs`。真实线程证明阶段重叠和失败合流，真实子进程证明超时/异常后代清理。安装后另行授权执行真实构建，比较同输入各阶段及总耗时；单元测试不代表真实提速数值或服务器验收。
- Forbidden action：不跳过统一校验/封包、不复用脏源码、不使两个镜像并行争用同一名额、不自动覆盖私密配置、不以修改超时掩盖失败、不停止无关进程。
- Evidence：记录提交、worktree、测试命令与结果、RED/GREEN、实际预算/测量值、各角色阶段与总时长、失败及清理结果；不记录密码或完整环境。开发证据见 `doc/tasks/20261208-parallel-build-pipelines/`。

阶段必查：固定输入 → 预算与环境校验 → 冻结版本信息 → 启动准备及角色分支 → 全部分支真实终态 → 统一验证封包 → 工作区收尾。Fail Fast 按 Blocker 执行；必须记录配置变更、版本、原失败和终态。执行器安装及真实业务发布属于独立授权步骤，本次源码修改不会自动更新正在运行的执行器。
