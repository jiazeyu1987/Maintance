# 两服同包发布验收

## 发布结果
- releaseTag：`2026-12-01-17-24-36`
- Git：`5c58315696cb87e60ed23f41a4f7ef55bca91fc3`；主线与origin/int_main核对一致。
- package SHA-256：`911b9ff2e25315edfe446a72c63d3ba639e58b3ec874badd6a061cf83d50fbad`
- manifest文件 SHA-256：`12e7958672ffd73db7f57233f035bb15e223bea4f64a1d589da913f80864c1c4`
- 同包续办`JOB-110c509364`、测试发布`JOB-420f68f7e5`、正式晋级`JOB-c68456cc20`、正式开放`JOB-339b42596b`均成功。
- 测试58、正式57均实际运行该包的前后端镜像，.env IMAGE_TAG一致，后端UP、前端HTTP200、maintenance=false。backupSourceBindingPending和runtimeOpeningPending均false，两项数据库只读标志均false。
- 两服schema摘要一致；迁移台账按各自环境验证，未要求两环境历史摘要相同。执行后及正式开放前的8项数据库契约均通过。
- 测试8项、正式7项原启用调度均按本轮回执恢复；未改变原暂停项。

## 页面和打印范围
真实登录后点击排产工单、工艺流程及损耗原因菜单，核必要接口业务成功、实际页面可用、层级与顺序正确、版本浮层和变更说明绑定本包。排产列表使用现有空数据，未伪造业务记录。
生产放行保留历史路径`/mes/production-release/pqc`；工艺流程位于工序管理，损耗原因位于生产执行且紧随生产放行。两服实际权限树和真实导航均通过。
打印助手验证两服18733公开地址、真实票据及认证iframe，并核主程序同包绑定；本轮未单独重建打印助手服务，未执行物理打印。未把发布基础冒烟写成完整业务E2E。
正式维护入口和公开入口均分别验证。10轮页面/调度检查的原始事件摘要、脚本SHA、时间窗口、逐项归因见page-acceptance.json。结论PASS_WITH_OBSERVATIONS：外部统计连接失败、部分外部头像502，以及事前只读保护拦截的非必要工作台上下文请求；所有必要功能通过，观察项原件保留，未设置全局忽略或隐去异常。

## 本次问题及处置
1. 初始新增SQL缺登记：协调应用提交b60b6a1ce，独立登记与迁移解析验证通过。
2. 新菜单迁移错误假定生产放行路径：真实两服查询与六份历史迁移指出正确起点，应用提交5c5831569；本任务再次在两服执行真实只读预检通过。错误候选162325正式abandon，从未部署。
3. 封包后Windows工作区删除180秒超时：保持原包和摘要，经正式同包续办完成清理与NAS上传，未重编译。首次续办漏顶层releaseTag被拒绝，纠正参数后成功；原失败保留。
4. 正式发布前既有ERP整轮同步未排空：暂停新调度后等待原库存8436及后续生产工单8440自然结束，直到fired/活动run/事务全部归零才晋级；未取消、删除或补改业务数据。库存同步的业务部分失败不被改写为成功。
5. 已作废工作区删除亦出现180秒超时：外置归属证明已落盘，实际目录与Git进程复核后使用同一正式清理器收口；未泛删未知目录。

## 隔离输入、命令和清理
所有源码验证/构建在本任务隔离worktree执行，部署从封存不可变包执行，主工作区不参与构建。私密执行脚本基目录为`C:/SpugHandoff/release/private/refresh-test-prod-20261201`，稳定执行器位于`C:/SpugHandoff/release/source/ops/spug/release-center`。

| worktree绝对路径 | 固定目标 | 命令/用途 | 新提交与最终清理 |
|---|---|---|---|
| C:/SpugHandoff/release/app-refresh-20261201 | 初始629，修复后b60，再固定5c5831569 | `python -X utf8 -B -m unittest scripts.preflight.test_release_source_registration`；正式`intruoyi_build.migration_inputs`；已提交新增迁移的两服只读预检 | 无新提交，5c已在int_main；25541受控文件核验，git remove exit0，登记与目录均无 |
| C:/SpugHandoff/release/build/2026-12-01-16-23-25 | b60b6a1ce | `build-release` JOB-332753ba0f；错误菜单起点候选停止并正式abandon | 无新提交，b60已包含于int_main；原超时保留，同一归属proof续核登记与目录均无 |
| C:/SpugHandoff/release/build/2026-12-01-17-24-36 | 5c5831569 | `actions.py action build-release build-menu-path-fix.json`；后端/前端/镜像/身份合同及封包；`resolve-task resume-sealed-172436-bound.json`正式同包续办 | 无新提交；官方buildWorktreeCleanup passed，登记与目录均无 |

部署/验证命令按阶段使用`actions.py action check-prerequisites/publish-test/promote-prod/accept-prod <该tag参数文件>`；真实页面为`menu-page-check.cjs`、`print-page-check.cjs`，调度为`scheduler-control-startupfix.cjs <tag> <env> pause/restore`；最终运行态为`final-runtime.py`和`prod-final-runtime.py`，均显式绑定tag、job及完整commit。失败和过程证据详见execution-log.md。
稳定执行器PID66112、创建时间1796061810.0183911、source/cwd保持原路径；本任务未启动或遗留其他运行控制台。无自有新实现提交需要融合，未删除或停止其他任务资源。

## 恢复与边界
测试服本次生成完整发布前恢复检查点；正式服使用已确认外部恢复责任策略，本次未生成新的正式全量恢复检查点，不将空recoveryFiles冒称备份完成。恢复原件及所有失败历史保留。
未部署59，未补业务数据，未修改NAS挂载/fstab，未覆盖其他任务脏改动或提交私密凭据。发布、验收、清理和稳定运行路径核验通过后从ready_for_closeout转completed。
