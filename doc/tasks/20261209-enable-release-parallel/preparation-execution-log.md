# 执行记录

BDD: 显式准备 -> Given 执行器支持提前准备，When 用户选择提前停写备份并提交固定源码构建，Then 同任务并行且保持停写到同包绑定或明确取消；普通构建不操作测试服。
BDD: 失败合流 -> Given 构建或准备失败，When 结束任务，Then 等待所有分支并保持原始失败及明确恢复责任。
基线1b6609eb；使用独立完整worktree，未安装/重启/发布。后续验证显式 Python -B，禁止生成未知缓存。

审计发现 prepareTest 原始能力与 UI 已实现：默认不选，显式提交 `prepareTest: true`，切换源码撤销选择；构建器先调用 `check_parallel_resources`，仅预算通过后 `preparation.start()`。`test_build_pipeline_integration.py` 中资源预算失败后 `preparation.start.assert_not_called()` 已验证不触发远端准备；未重复实现此合同。

agent2 提供能力键 `earlyProdOriginCheck` 与请求字段 `earlyProdOriginCheck`（只读起点预警、默认 false）。UI 新增独立 checkbox，支持其能力存在时显示，提交仅按 capability 发送，源码变更会清除两项选择，真实执行记录显示 warning 提示且明确不能替代晋级实时检查。未修改 agent2 executor/模块。

REGRESSION: 清除仅本子进程的 GIT_CONFIG_* 注入后，`python -X utf8 -B -m unittest test_parallel_test_build test_build_pipeline_integration test_build_resources test_executor_test_preparation test_test_preparation_agent test_preparation_guard test_preparation_transport` -> 93 tests PASS；`node test_ui_test_preparation.cjs` PASS；`node --check ui/app.js` PASS；`git diff --check` PASS。首次错误运行因 Python 命令 cwd 为仓库根（模块路径不对），随后在 release-center cwd 重跑通过；首次 UI RED 是测试固定值 capability 在 negative step 后未恢复，修正测试夹具后通过，不涉及产品缺陷。

严格TDD追溯：RED 使用提交 `1b6609eb00547a59033e296e1f75b5af681586c5` 的旧 `ui/app.js`，与本任务新增断言的 `test_ui_test_preparation.cjs` 在独立系统临时目录组合执行；退出码1，预期断言失败：旧页面的 `testPreparationOption()` 未包含“构建时提前检查正式服起点”。临时目录由 Python `TemporaryDirectory` 自动清理，未写入repo。GREEN 使用本worktree UI，`node ops/spug/release-center/test_ui_test_preparation.cjs` 通过；`node --check ops/spug/release-center/ui/app.js` 通过。

限制：当前机 Docker `docker info` 已经报告退出1，且稳定执行器私密配置没有 `parallelBuildResources`，不能实际安装/构建或开始测试服准备。本子任务未访问或修改服务器，不声明实际停机备份并行效果。
