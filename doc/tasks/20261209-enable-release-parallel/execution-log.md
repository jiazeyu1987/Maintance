# 执行记录

BDD: 正式服早期预检绑定构建版本 -> Given 新建任务尚无 releaseTag，When 构建冻结版本并在编译前启动只读预检，Then 预检记录绑定该任务真实 releaseTag，在构建分支期间运行，且构建在冻结前失败时不会触发正式服查询。
RED: 固定 Python 3.12.14 `-X utf8 -B -m unittest test_early_prod_preflight` -> 4 项中 1 项失败。新任务在构建入口分配版本前已发出只读查询，持久记录 `releaseTag=None`。
GREEN / REGRESSION: 预检在源码、版本和本地资源准入后启动。真实线程定向回归含构建流水、测试准备、运行时、准备传输、资源和正式预检，共 164 项 PASS（8.038 s），覆盖新任务实际版本及前置失败不触发读取。

MERGE: `int_main` 快进至 `766ae3ec5a9177de67a9406e4e45b7307df21587`，集成 worktree 同提交，定向 164 项再次 PASS（8.263 s）。Docker Desktop Linux 引擎实际 28 CPU、总内存 15.46 GiB，两份构建基础镜像均在。保留后端 4 GiB 和前端 8 GiB 堆预算，以及分支、镜像和主机余量共 6 GiB。最近一次静态安装预检宿主可用 16.55 GiB，低于实际开工门槛 18 GiB。安装服务与运行构建独立，容量不足时拒绝构建并在测试服停写前退出。

GREEN: experience-preflight -> PASS，安装计划从已融合提交提取文件，原配置和运行身份已固定，历史 645 任务 75 包无活动、待收尾或待准备的占用。唯一已知测试服自动恢复 unit 只读查询为 not-found/inactive。正式执行安装器在状态锁下保全原配置、SQLite 全量语义和源码摘要，同卷替换探针和 ACL 通过后替换，沿原 argv/路径启动，复核真实 HTTP 和完整历史。

GREEN: 本机执行器原稳定路径启动，PID 23960 实际拥有 18112 监听；认证 GET identity、state 均为 200。提交源码安装读回、原无关文件、完整 SQLite 历史和原私密配置字段保持。备份、被替换原件和摘要都在 `C:/SpugHandoff/release/private/parallel-activation-20261209`。

GREEN: experience-preflight -> PASS，页面采用上一发布优化已经验证的 18081 稳定入口。容器内外实际页面文件与原 alias 的 SHA 一致。已提交变更三方应用到稳定页面，唯一冲突中保留安装版的显示行并且只增加提交里的构建选项，反向恢复原字节通过。原稳定页面回归、候选稳定回归、两套并行功能页面回归及 Node 语法检查均通过。应用阶段固定原入口、备份原件、独立版本、配置检查、原 master 与新 worker 代际及内外 HTTP 双验证。

GREEN: 18081 页面切换至独立候选，Nginx 配置检查、同一 master、新 worker 代际、内外 HTTP 及原文件指纹保持通过。实际 JS 摘要 `ff8ff96f6f204e75fb5a0b5f02b14fc0dea3ba89fc15201ef939c14ec6746358`，首页 HTTP 200。应用所有步骤只针对上一优化任务的 18081 稳定入口。

GREEN: 安装态生产 `check_parallel_resources` 读取实际宿主和正式配置，使用从应用提交 `35a83ceba64528fa967a1bad10fc396153387783` 提取的 Maven 配置，在实测 15895 MiB 时命中 18432 MiB 资源门禁。测试服无操作，执行器历史指纹保持，未启动业务发布。页面检查包括实际 HTTP 与已提交 UI 合同，浏览器登录测试未运行（指定 D 盘 Playwright 规范路径不可用）。

Worktree: `C:/Users/D01021/.codex/worktrees/release-parallel-integration/Maintance`，安装输入 `766ae3ec5a9177de67a9406e4e45b7307df21587`，已融合。构建命令未执行。验证命令为本页 164 项组合、两个 UI 真实文件回归、资源函数实测和实际 HTTP 两端。三子工作区已经归档。本聊天集成 worktree 待通过 Codex 归档门禁。

BLOCKER: worktree closeout -> 归档工具返回 `The task's primary checkout cannot be removed.`，本聊天主工作区仍登记，保留工作区。实现与启用记录均已融合，已安装功能通过实际入口验证，收尾未标为 completed。

2026-12-09：用户授权三子 agent 分别执行三项优化，主 agent 复核集成。已核前序发布和并行构建任务 completed。bootstrap 按 UTF-8 读取规则和经验入口；继续逐项读取命中文档后才执行高风险动作。

BDD: 并行发布编排 -> Given 已固定源码、明确资源预算和目标环境，When 开始构建，Then 独立编译流水与已授权环境准备并行、正式只读差异检查提前产生证据，部署仍须满足包成功、备份成功、目标身份一致及即时准入；任一失败必须显式终止或收束并保留恢复责任。

2026-12-09续办：用户明确“我不懂代码，你来执行”，授权继续本机Docker准入和执行器安装启用。`GREEN: experience-preflight -> PASS`：重新检查parallel-build-pipelines/test-build-preparation/release-backup-restore/release-agent-checklist、Windows原子替换/ACL门禁、worktree门禁与任务证据；修复/启用范围仍仅本机执行器，不含发布或服务器写入。先只读检查Docker Desktop安装路径、执行器身份、活动任务、配置原件和替换探针，结果通过后再启动本机Docker Desktop。

REGRESSION: 原稳定基础套件合并新检查和UI后，`python -X utf8 -B -m unittest test_early_prod_preflight test_build_resources test_build_pipelines test_build_processes test_build_pipeline_integration test_build_recurrence_guards test_build_stages test_build_state_lock test_parallel_test_build test_preparation_transport test_executor_test_preparation test_preparation_abort_resume test_test_preparation_agent test_preparation_guard test_interruption test_release_precheck test_intruoyi_build test_technical_verification test_release_recovery test_intruoyi_runtime test_release_prerequisites test_build_cleanup_state test_state_store_incremental` -> PASS，350 tests，71.549 sec（在7590b424合并结果对应worktree执行）。随后early-preflight锁内原子保存修正提交3cd3bccf被集成；扩展定向回归 `test_early_prod_preflight test_build_state_lock test_parallel_test_build test_build_pipeline_integration` -> PASS，17 tests。UI `node --check ui/app.js`、`node test_ui_build_pipelines.cjs`、`node test_ui_test_preparation.cjs`、`node test_ui_remote.cjs`、`git diff --check` 均PASS。

正式预警能力提交：28631d57 + 屏障测试71e05c8a + 状态原子保存218c459a；集成提交分别为ed30c601/e06e0713/3cd3bccf。UI入口提交f726243a（集成f4706179）+ RED证据1cf7f61a（集成619e47d8）。安装准入记录3627c159（集成0c3a6c6f）。所有三份子worktree的代码均以可审阅提交到达集成分支；没有执行真实发布、Docker build、服务器写入、停服备份、安装或进程重启。

BLOCKER: actual activation -> Docker Desktop Linux engine管道 `//./pipe/dockerDesktopLinuxEngine` 不存在，Docker总内存/CPU读数未知；私密执行器配置未含 `parallelBuildResources`；当前18112监听与稳定进程未发现，但稳定服务身份/任务状态未完整证明为空闲。缺少真实engine准入时不能采用文档示例预算或安装并行功能。待Docker实际可用、七项配置按实际资源审核、完整安装输入闭包就绪及活动执行器身份核验后，在用户授权任务内续行安装与无业务发布的功能验证。

MERGE: `int_main` 已快进到7590b4241213bcf472e111663b1e3bdf301ba9fa，包含正式服起点预警模块及UI显式开关、测试记录。合并后在隔离worktree确认HEAD与int_main相同、Python 350项及UI回归通过。保留主工作区其他既有修改；仅本任务路径融合。用户工作区原任务草稿完整SHA保存在C:/SpugHandoff/release/preserved-main-task-draft-20261209；request-command-log当时版本亦在C:/SpugHandoff/release/request-command-log-before-merge-20261209.md留原字节。合并后任务记录以已提交版本为准。

Preflight: 稳定执行器历史安装证据为 commit af5664b9，记录时PID62800；当前通过18112 listener和进程命令行只读检查未找到稳定执行器监听/进程，历史PID已不存在。稳定源/私密配置/状态目录仍存在。不得把历史安装记录当当前运行状态。

Environment: 宿主资源探针28CPU、可用约22.64GiB；Docker CLI已安装但Docker Desktop Linux引擎管道不存在，`docker info --format '{{.NCPU}} {{.MemTotal}}'`因 `//./pipe/dockerDesktopLinuxEngine` 不存在失败，未启动Docker。私密执行器配置原先没有parallelBuildResources。文档示例最低host预算18GiB只是示例；Docker引擎总资源未知，因此不写私密配置/不安装/不宣称实际启用。

RED (environment): Docker引擎资源观测 -> FAIL，daemon named pipe不存在；配置预算不完整。Blocker: 无法证明 Docker image-build 预算且原私密资源合同尚未设置。

REGRESSION: 基线构建/准备/发布检查套件首次在被执行环境继承的 `GIT_CONFIG_COUNT/KEY/VALUE` 项互相不一致且部分值为空时运行，`Ran 347, FAILED (errors=31)`；错误均发生在临时git init或rev-parse载体初始化，排除后重试。测试子进程级删除所有 `GIT_CONFIG_*` 环境变量（未修改用户/global Git 配置）后，同一命令 `python -X utf8 -B -m unittest test_build_resources test_build_pipelines test_build_processes test_build_pipeline_integration test_build_recurrence_guards test_build_stages test_build_state_lock test_parallel_test_build test_preparation_transport test_executor_test_preparation test_preparation_abort_resume test_test_preparation_agent test_preparation_guard test_interruption test_release_precheck test_intruoyi_build test_technical_verification test_release_recovery test_intruoyi_runtime test_release_prerequisites test_build_cleanup_state test_state_store_incremental` -> PASS，347项，77.841秒，0skip。保留Python3.14归档提取弃用警告。

REGRESSION: 基线页面 `node --check ui/app.js`、`node test_ui_build_pipelines.cjs`、`node test_ui_test_preparation.cjs`、`node test_ui_remote.cjs` -> PASS。

第2项提交28631d57已cherry-pick至本集成worktree，提交为ed30c601（功能与原任务记录）。单测 `python -X utf8 -B -m unittest test_early_prod_preflight` -> PASS，3项。Code review发现原“overlaps build”测试尚无线程同步证据，已让子任务补Event/Barrier并再提交；当前agent尚有待交修复，不能将该项合并验收为完成。

正式服预警测试真实重叠修正提交71e05c8a已cherry-pick，集成提交e06e0713；同一定向命令再跑为3/3 PASS，并用threading.Event证明构建回调处于活动中时observe worker已经进入。error detail不保存远程异常原文，降低敏感路径/凭据写入风险。
