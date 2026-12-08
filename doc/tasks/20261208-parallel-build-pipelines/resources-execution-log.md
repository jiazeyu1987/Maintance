# 并行构建资源门禁

- BDD: Given 显式预算和真实主机/引擎容量，When 启动准备之前检查，Then 两分支内存预算加单镜像预算与预留通过才允许开始；缺失、未知和不足立即失败。
- RED: `python -X utf8 -B -m unittest test_build_resources -v` -> FAIL，缺少 build_resources 模块。
- GREEN: 同命令 -> PASS，8 tests；覆盖边界容量、未知/不足、配置缺失/错误、继承 heap 参数冲突、无关选项保留、状态保存锁与失败传播。
- 新文件 build_resources.py / test_build_resources.py；未操作服务器、未真实构建、未修改私密配置。
- parallelBuildResources 必填正整数：backendMaxHeapMiB、frontendMaxHeapMiB、branchOverheadMiB、hostReserveMiB、imageBuildMiB、dockerReserveMiB、minimumHostCpus（至少 2）。禁止未知键以捕获拼写错误。
- 主机可用内存至少为两 heap + 2 × branchOverhead + imageBuild + hostReserve。Docker 总容量至少 imageBuild + dockerReserve，且至少 2 CPU；总容量不冒充空闲量。
- JVM / Node 设置最大 heap，其他预算为容量预估而非 RSS 或 CPU 硬限制，也不保留对抗无关进程的容量。环境变量不写入任务状态，状态只保存预算和容量证据。
- 固定 maxImageBuilds=1，由流水线共享 semaphore 控制；不添加 Docker build 不支持的 CPU/内存 CLI 参数。
- 返回 backendEnv/frontendEnv 完整继承环境、maxImageBuilds、budgets、evidence；调用点必须传给依赖安装与各编译命令。
- 后续 BDD: Given 冻结源码项目级 JVM 配置或继承 Maven 选项覆盖预算，When 检查资源，Then 在 Docker 探针之前拒绝，并固定 Maven 配置发现范围。
- 第二轮 RED：新增 3 场景运行 -> FAIL（2 failures / 1 error），证明原实现未检查项目配置、额外 Maven 环境与冻结配置根。
- 第二轮 GREEN：同命令 -> PASS，11 tests。检查冻结 worktree 根与 IntRuoyiBackend 下 `.mvn/jvm.config` 的 Xmx/Xms/HeapSize/RAM 参数；拒绝配置 symlink、不同继承 Maven base，保留其他项目参数。
- 只读核对本机 Maven 3.9.12 `bin/mvn.cmd`：其读取 MAVEN_DEBUG_OPTS、JVM_CONFIG_MAVEN_PROPS、MAVEN_BASEDIR、个人 mavenrc_pre。将额外 JVM 环境纳入冲突门禁；返回环境固定 MAVEN_BASEDIR/MAVEN_PROJECTBASEDIR 为冻结源码内最内层 `.mvn` 所在目录（均不存在则 backend），并设 MAVEN_SKIP_RC=1，避免个人启动脚本更改已核预算。流水线固定 Maven cwd=backend。
