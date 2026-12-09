# 执行记录

2026-12-09：用户授权三子 agent 分别执行三项优化，主 agent 复核集成。已核前序发布和并行构建任务 completed。bootstrap 按 UTF-8 读取规则和经验入口；继续逐项读取命中文档后才执行高风险动作。

BDD: 并行发布编排 -> Given 已固定源码、明确资源预算和目标环境，When 开始构建，Then 独立编译流水与已授权环境准备并行、正式只读差异检查提前产生证据，部署仍须满足包成功、备份成功、目标身份一致及即时准入；任一失败必须显式终止或收束并保留恢复责任。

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
