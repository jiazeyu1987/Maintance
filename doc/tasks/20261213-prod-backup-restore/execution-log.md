# 执行记录

- BDD：六步同版发布、正式备份及审查服恢复。Given 同一 `releaseTag=2026-12-13-22-44-50` 已完成构建、测试服和正式服发布且正式服健康，When 从真实 Spug 页面创建全量基线、按该链准备并恢复 `.59` 空目标，再创建增量点并按 FULL→增量链恢复，Then 每个原生操作均为 SUCCEEDED，目标数据、附件、登录和页面检查通过，且每步保留独立耗时。
- 已完成且不重跑：该单一 releaseTag 的构建、测试服发布、mark-tested、正式服发布及正式验收。原生操作结果在此前 release 日志；本任务只续接备份、恢复阶段。
- GREEN: experience-preflight -> pending for production backup and target preparation. Target freshness remains a hard restore blocker until a new real preparation passes admission.

## 2026-12-14 续接只读核查

- 真实登录成功，正式服来源 `intruoyi-57-safe-20261024-v1` 的认证选择查询 HTTP 200、`fullReady=true`、21个父链、22个恢复点；当前未列新 `.59` 目标为可用。读取时间：`2026-12-13T17:36:54.922435Z` 至 `17:40:07.722189Z`，客户端单调时钟 `192.7998526s`。查询无写入。原始脱敏摘要：`C:\SpugHandoff\release\sixstep-timed-20261213\20261213T173654922435Z-inspect-target-selection.stdout.private.log`。
- 准备记录 `prepare-94bc75c6-47c6-4ce4-95f7-34c3f00bc118` 为历史 `READY`，但结束时间是 `2026-11-23T04:11:37.447079Z`；三阶段都成功只证明依赖、清理、初始化。精确查询耗时 `34.9667252s`（`2026-12-13T17:49:11.182705Z` 至 `17:49:46.149078Z`）。
- 同一真实选择响应的 `freshTargetConfigRefs` 仅包含旧目标 `intruoyi-main-57-safe-restore-20261105-v2`，缺少准备记录目标 `spug-empty59-27cd946a9fc0`。所以该 READY 不满足恢复准入，未提交恢复。
- 容器 `intruoyi-spug-transfer-spug-1` 的 bind source 是历史 `D:\ProjectPackage\Int\IntRuoyiMaintance\ops\spug`；主机该路径不存在。当前可用 Compose 文件 `C:\Spug\Spug-complete-20261022-151627\compose.transfer.json` 指向 `C:\Spug\runtime\ops\spug`，但实际容器仍加载旧摘要（adapter `15a9b26d…`、entry `d846e87c…`）；本任务提交候选文件摘要与运行文件不同。未重建容器或写改其配置。
- 容器进程只见 supervisor、Spug web/worker、Nginx、Redis、release bridge 和 entry，无备份/恢复子进程；正式来源操作历史无活动任务。另一 Spug 容器及数据库未触碰。
- 全局只读历史 GET HTTP 200：349 条操作，`RUNNING/PENDING/UNKNOWN/DISPATCHING/SUBMITTED` 为 0。客户端读取 `130.0318432s`（`2026-12-13T18:00:28.123454Z` 至 `18:02:38.155024Z`）；无副作用。
- 当前候选代码验证：`python -X utf8 -B ops/spug/test_prepare_target_registration.py` -> 4/4 PASS；`python -X utf8 -B ops/spug/test_smallapp_cross_route.py` -> 12/12 PASS；`pytest` 不在所选 Python runtime 中，退出 `No module named pytest`，未把它计为代码失败或通过。
- 失败/低效只读诊断计时：未认证 API 请求 5.2091691s、退出1（`SPUG_LOGIN_REQUIRED`，请求缺 `X-Token`）；认证目标选择请求 192.7998526s、HTTP200；准备记录 GET 34.9667252s、HTTP200。以上均非备份/恢复操作耗时。
- 临时发布 worktree：`C:\SpugHandoff\release\spug-runtime-20261214`，目标提交 `a27056290b271da76e1f8b70d7e42faa265d1dd8`，稀疏检出仅含 `ops/spug`，实际文件 218 个，`git status --short --branch --untracked-files=no` 干净。首次完整 checkout 4,745 文件在约2分钟仅到4%，已中断；精确删除该初始化 worktree后以 `--no-checkout + sparse-checkout + reset --hard` 重建。无新提交。
- Compose 配置预检通过：原项目 `intruoyi-spug-transfer`、镜像 `intruoyi-spug-transfer:20261022-151627`、端口 `127.0.0.1:18080`、数据库及 named volumes 与现容器一致；只把 `/opt/intruoyi-spug` 的只读 bind source 指向上述提交 worktree，执行指定服务时 `--no-deps`。数据库、Spug data/service/integration_records/repositories 卷及 18081 实例不变。
- GREEN: experience-preflight -> PASS for restarting only the 18080 Spug service with the committed `ops/spug` source. Evidence: zero active operations across 349 history rows, no backup/restore subprocess, no release child process, exact single-container Compose config, existing named volume identities, clean isolated worktree and 16 target-routing/registration tests PASS. This PASS does not waive the live `.59` target admission failure; no backup/restore dispatch is authorized until re-preparation returns READY and the new ref is present in live `freshTargetConfigRefs`.
- BDD：Windows检出后在 Linux 容器执行脚本。Given `ops/spug` 的 shell 脚本从已提交 worktree 挂入 `/bin/sh` 容器，When 容器执行入口脚本，Then 所有 tracked `.sh` 文件应使用 LF 且统一属性为 `eol=lf`，Spug 只启动一次并进入稳定运行态。
- 首次重建：`docker compose … up -d --no-deps --force-recreate spug` 客户端耗时 `12.6339299s`、Docker CLI exit 0；新容器 `d4bb2cda…` 随后进入 restart loop，数据库容器 `53127503…` 及所有 named volumes 身份保持。页面/备份/恢复尚未执行。
- 失败原件：私有容器日志反复报告 `/opt/intruoyi-spug/smallapp_bootstrap.sh: 4: set: Illegal option -`。停止精确 18080 Spug 容器以终止重启循环；数据库保持 running。只读字节检查确认挂入的 `smallapp_bootstrap.sh` 为 CRLF（6 CRLF）；仓库 `core.autocrlf=true`，该文件当前 `git check-attr eol/text` 均为 unspecified。判定 Windows 检出转换造成 shell 在 Linux 下不可执行；先修复属性并用回归防止复发，再重建。
- RED: `python -X utf8 -B ops/spug/test_shell_script_line_endings.py` -> FAIL, `eol: unspecified`（104.228s；当时尚未加入仓库级属性）。当前主机 `python.exe` 指向 WindowsApps 占位程序，后续 Python 调用均无输出、无实际解释器执行；因此以 Git 属性、提交 blob 和字节检查完成当前验证，并记录无法在本机运行 Python unittest。
- 修复提交：`f6c6dd65` `任务: 固定Spug脚本LF换行`，只含 `.gitattributes`（`ops/spug/*.sh text eol=lf`）和 `ops/spug/test_shell_script_line_endings.py`。`git check-attr` 返回 `eol: lf`，Node/Git 等价回归检查确认 1 个 tracked shell 文件的属性为 LF、提交 blob 无 CRLF；临时发布 worktree 删除该脚本后从目标提交重新检出，字节检查 `CRLF=0`。
- 第二个问题在重建后被运行态核验捕获：容器 `docker inspect` 的 bind Source 仍显示历史 D 盘路径，但容器内新增的 `prepare_target_registration.py` 和关键启动脚本 SHA 与提交 `f6c6dd65` 临时发布 worktree 一致，且候选独有文件实际存在于容器。运行态以容器内文件 hash 验证为准，保留 inspect Source 路径矛盾作为证据；不得只凭 Compose 渲染配置宣称挂载路径。
- 修复重建计时：`2026-12-13T19:21:43.5451413Z`–`19:21:47.7171116Z`，CLI `up -d --no-deps --force-recreate spug` 4.1665809s，exit 0。新容器 `1949da22…` restartCount=0，数据库仍为 `53127503…`，18080 页面 HTTP 200。日志显示 API、worker、Nginx、Redis、桥接与备份入口 RUNNING。容器没有 supervisorctl 配置段，其 `supervisorctl status` 返回配置错误；不影响 supervisor 本体日志的 RUNNING 证据。
- 登录后的真实 Spug UI 只读核验成功；生产来源 `intruoyi-57-safe-20261024-v1` READY、21 parent chains、22 recovery points；selection HTTP 200 的 `freshTargetConfigRefs` 仍只有旧目标 `intruoyi-main-57-safe-restore-20261105-v2`，不含本次 `.59` ref，故恢复提交继续阻止。执行器空闲复核：349条历史、0个 pending/unknown/running/dispatched/submitted。
- GREEN: experience-preflight -> PASS for the next single real-UI FULL backup on formal source `intruoyi-57-safe-20261024-v1`. Evidence: authorized same releaseTag already prod-accepted; authenticated browser login; source validated `fullReady=true`; backup executor selection enabled; 349 history records with zero active/unknown work; current Spug container stable; no restore will dispatch until new `.59` preparation is READY and its target appears in live fresh refs. NAS remains preserved.
- 首次全量备份 UI 尝试没有收到明确提交回执，客户端 111.3408609s。按原编号核对后操作历史仍为 349 条、active=0，且最新正式源操作仍在 2026-11-23；确认没有分派，故这次尝试未产生备份副作用。根因是 Playwright 页面跳转后未等待 `#simple-refresh` 初始化便改选控件，UI 状态仍在“核对服务器配置”。已修正脚本为先等待初始化完成，再验证产品/服务器/模式/类型/应用/来源及按钮启用状态后才点击。
- 第二次仍在提交前超时（112.0025996s），操作历史复核仍 349 条无活动项；修正脚本时把 Playwright `waitForFunction` 的 options 放入了 arg 槽，未生效。更新为 `waitForFunction(fn, null, {timeout:120000})`，任何点击只发生在初始化控件启用且完整表单断言通过之后。
- 第三次同样在提交前超时 111.9591404s；再审脚本发现另一个 readiness wait 仍错误传递 options，无法确认控件初始化。历史仍未产生新操作。统一改成正确签名并添加阶段标记；所有 readiness 条件先满足、页面字段断言通过后才允许执行单次点击。
- 第四次只打开了产品“开始备份”的确认对话框，脚本错误地等待 POST 而没有确认第二步；112.4786693s 后超时。随后按历史复核仍为 349 条、active=0，确认没有 POST/任务。页面要求两次明确 UI 操作；现在脚本会先核对确认摘要精确包含“全量备份”、生产 `.57` 和来源 ref，再点确认提交一次。
- FULL backup 真实 UI 提交成功，HTTP 202，operation `smallapp-baafbf95572d40a2af857ee89723e61c`，action FULL、source `intruoyi-57-safe-20261024-v1`，UI确认摘要正确。浏览器提交流程 `2026-12-13T19:50:02.1681895Z`–`19:50:46.0482530Z` 43.8751873s；最终确认点击时刻 `19:50:26.090Z`；原生 operation createdAt `19:50:45.339062+00:00`。
- 按原 operation 查询（真实登录 UI session 的只读最终核验）：当前 HTTP 200，`dispatchState=DISPATCHING`、`result=RUNNING`、`ORIGINAL_OWNER_RESULT_NOT_READY`。阶段 `archive-admission` `19:51:04.038233Z`–`19:51:05.730381Z` = 1.692s SUCCEEDED；`source-capture` 从 `19:51:05.732739Z` RUNNING，尚无结束时间。原生事件已记录来源预检、依赖检查、镜像导出完成、配置和镜像捕获、两次 STOP 请求及 writers-stopped/database-fenced；正在继续查询，不发起第二个备份。
- 后续只读轮询分别在 `20:00:16.2264133Z`、`20:01:55.5948463Z`、`20:03:11.4583126Z` 开始。到最后一次查询，source-capture 已运行约 12m08s；progress HTTP 200、仍为 RUNNING，事件和原操作号保持一致。
- 操作提交后执行器历史仍显示 349 条，是因为当前原生任务尚未落入 Spug History；审查服操作账本新增原 operation 记录并保持原请求身份。后续诊断 UI 请求 `smallapp-cc5562363e184eab80bc55b019e73511` 收到 HTTP409，原任务仍在占用同一来源；未产生第二个原生 operation，已停止所有后续提交并只查询 operation `smallapp-baafbf95572d40a2af857ee89723e61c`。
- 只读底层证据更正：`capture-terminal.json` 的 PID `22117` 是一次入口查询进程（19:51:12Z 以 3 返回），其 `capture-output.json` 为 `TERMINAL_UNKNOWN / MINIMAL_OPERATION_IN_PROGRESS`；这不是底层采集作业终态。真实作业 PID `22195` 仍存活，工作子进程 PID `22200` 也仍运行。20:27:47.370442Z 到 20:29:42.653964Z，PID 22200 的累计 `write_bytes` 从 15,452,229,632 增至 15,837,536,256（增加 385,306,624 字节），`write_chars` 从 17,536,182,791 增至 17,922,117,828；PID 16717 的 `write_chars` 从 19,119,832,722 增至 19,898,797,714。多个活动进程仍在读写，不能把此次任务判为已结束或重提。查询到 20:29:42Z，Spug 仍 HTTP 200 / RUNNING，source-capture 自 `19:51:05.732739Z` 未结束；尚未有终态回执。
- 已识别的效率风险：远端操作目录已有 1,939 个文件、至少 111 个 `capture-query-*` 轮次；wrapper 对同一 operation 重复启动短等待查询。该现象增加操作证据文件，但当前证据未显示它停止底层作业。暂不修改/重启正在执行的正式来源进程；先让原任务安全到终态，再评估把同一 operation 查询改为受控退避并用 RED/GREEN 回归覆盖。
- 后续只读采样：`2026-12-13T20:33:06.349321Z` 至 `20:33:55.674635Z`，底层子进程 `22200` 保持存活；`write_bytes` 增加 169,594,880 字节、`read_chars` 增加 336,364,085 字节、`write_chars` 增加 169,853,108 字节。正式 UI 再次返回该原 operation RUNNING，步骤仍为 source-capture。自阶段开始到样本结束已 `2,569.942s`（42m49.942s），仍无终态，未重提任务。
- `2026-12-13T20:36:15.535984Z` 复核：Spug 仍 HTTP 200 / RUNNING，同一 source-capture 未结束。PID 22200 的 `write_bytes=17,235,947,520`；较 20:33:55.674635Z 增加 502,870,016 字节，`write_chars=19,322,636,768`，持续有实际数据流。阶段累计 `2,709.803s`（45m09.803s）；没有终态或可用备份点。
- `2026-12-13T20:38:23.614294Z` 复核：UI 仍 HTTP 200 / RUNNING；PID 22200 存活，`write_bytes=17,675,149,312`、`write_chars=19,762,521,460`。stage累计 `2,837.882s`（47m17.882s），FULL仍在source-capture，无终态、未重提。
- `2026-12-13T20:41:15.496543Z` 复核：UI 仍 HTTP 200 / RUNNING；PID 22200 活动，`write_bytes=18,286,338,048`、`read_chars=32,604,060,772`。source-capture累计 `3,009.763804s`（50m09.763804s），无阶段结束/错误回执，未重提。
- `2026-12-13T20:43:22.171480Z` 复核：UI 仍 HTTP 200 / RUNNING；PID 22200 活动，`write_bytes=18,721,660,928`、`read_chars=33,492,256,159`。source-capture累计 `3,136.439000s`（52m16.439000s），无终态，未重提。
- `2026-12-13T20:45:23.180440Z` 复核：UI 仍 HTTP 200 / RUNNING；PID 22200 活动，`write_bytes=19,159,662,592`、`read_chars=34,378,090,790`。source-capture累计 `3,257.448000s`（54m17.448000s），无终态，未重提。
- `2026-12-13T20:47:43.096797Z` 复核：UI 仍 HTTP 200 / RUNNING；PID 22200 活动，`write_bytes=19,668,901,888`、`read_chars=35,399,272,659`。source-capture累计 `3,397.364000s`（56m37.364000s），无终态，未重提。
- `2026-12-13T20:49:49.875014Z` 复核：UI 仍 HTTP 200 / RUNNING；PID 22200 活动，`write_bytes=20,125,061,120`、`read_chars=36,318,072,982`。source-capture累计 `3,524.142275s`（58m44.142275s），无终态，未重提。
- `2026-12-13T20:51:24.893529Z` 复核：UI 仍 HTTP 200 / RUNNING；PID 22200 活动，`write_bytes=20,473,196,544`、`read_chars=37,018,423,844`。source-capture累计 `3,619.161000s`（60m19.161000s），无终态，未重提。只读检查当前 `job-configuration.limits.clientWaitSeconds=5`，说明每轮入口查询的短等待上限为5秒；这解释了反复 `capture-query-*` 的增长，但没有证明底层 job 超时。
- `2026-12-13T20:53:34.758017Z` 复核：UI 仍 HTTP 200 / RUNNING；PID 22200 活动，`write_bytes=20,937,510,912`、`read_chars=37,969,097,511`。source-capture累计 `3,749.026000s`（62m29.026000s），无终态，未重提。
- `2026-12-13T20:55:49.566936Z` 复核：UI 仍 HTTP 200 / RUNNING；PID 22200 活动，`write_bytes=21,433,942,016`、`read_chars=38,983,986,648`。source-capture累计 `3,883.834000s`（64m43.834000s），无终态，未重提。
- `2026-12-13T20:57:56.647342Z` 复核：UI 仍 HTTP 200 / RUNNING；worker PID 22200 活动，`write_bytes=21,714,300,928`、`read_chars=72,429,165,850`、`write_chars=56,052,460,722`。先前关联的 PID 16717 与容器 PID 16683 已退出，可能已离开数据库导出子过程；worker 本身仍工作，不能据此判断总体采集完成。source-capture累计 `4,010.915000s`（66m50.915000s），无终态，未重提。
- `2026-12-13T21:02:07.433322Z` 只读活动复核：Spug UI 在 `21:00:46.834862Z` 仍为 RUNNING；采集目录统计 4,986 个文件、18,151,627,863 字节，最新文件 mtime 约 `20:57:47Z`；至本样本 worker PID 22200 块写入仍为 21,714,300,928 字节，进程处于 poll 等待，主作业 PID 22195 处于定时休眠。目录/字节自 `20:57:56Z` 后未显示新增；主 operation 尚未结束。需继续核对是否长时间轮询停滞，禁止凭未知终态重发。
- 正式源容器只读检查：`intruoyi-backend` exit 143、结束于 `2026-12-13T19:53:18.366833055Z`；`intruoyi-frontend` exit 0、结束于 `2026-12-13T19:53:48.542040487Z`；与 operation 的 STOP/container command 事件吻合，当前无同名替代容器。采集代码的 `minimal_capture_worker.restore()` 在捕获结束后负责恢复被其停止的 writer；不能在数据库仍 fenced、同一 capture worker 活动时人工并行启动，避免破坏一致性。持续监控服务恢复与原 operation 终态。

## 后续只读复核

- `2026-12-13T21:07:59.631123Z` 复核：采集目录增至5,183文件、18,157,747,352字节，较 `21:02:07Z` 增加197个文件、6,119,489字节，最新文件 mtime 与观察时间吻合；PID 22200 仍存活。source-capture累计 `4,613.899000s`（76m53.899s）；Spug仍RUNNING，前后端原容器仍EXITED。
- `2026-12-13T21:03:46.777389Z` 与 `21:07:59.631123Z` 进程状态样本：作业 worker PID 22200 仍存在；目录在等待期间未改变，worker 处于 Docker/API poll 或事件等待；到 `21:07:59Z` 文件数、目录总字节及最新 mtime 又开始前进。未判失败或重提。
- `2026-12-13T21:10:16.733320Z` 复核：采集目录5,373文件、18,195,370,671字节，较21:07:59新增190文件、37,623,319字节；worker PID 22200 活动。source-capture累计 `4,751.001000s`（79m11.001s）。Spug仍RUNNING；正式前后端仍EXITED。

## 操作计时

正式操作每次以页面点击前后的 `UTC + perf_counter_ns` 记录客户端时长；按原 `operationId` 轮询，不重复提交。每个 FULL、INCREMENTAL、RESTORE 的原生阶段耗时从成功回执的 `startedAt/finishedAt` 计算，单列排障等待和重试。当前本轮成功备份/恢复数为 0；不会把历史运行耗时记到本轮。

## 2026-12-14 失败终态确认与修复续接

- 原 FULL `smallapp-baafbf95572d40a2af857ee89723e61c` 终态：`FAILED_RETAINED`，`FORMAL_CAPTURE_PIPE_DEADLINE`，actualExitCode=1。`source-capture` 为 `2026-12-13T19:51:05.732739Z` 至 `2026-12-13T21:12:14.075910Z`，精确 `4868.343171s`；outer operation 完成于 `21:12:14.668146Z`。失败原件保留，不作为恢复点。
- 恢复证据：`source-restoration.json` 为 `restored=true`；数据库标志于 `21:12:11.474539Z` 恢复，backend `WRITER_RESTORED` 后容器命令于 `21:12:13.068867Z` 结束，frontend `WRITER_RESTORED` 后容器命令于 `21:12:13.748334Z` 结束。后续只读状态确认 backend/frontend running、restartCount=0。未进行人工并行启动。
- 已知的代码证据：`drain_owned_process` 每个 selector 周期及每个 ready event 都执行 `guard()`；FULL SQL dump 的 `DumpOutput.write`、压缩输出 `HashedOutput.write`、`_Writer.write/_owned/charge` 又会重复执行 deadline、source owner 和磁盘预算检查。实际异常只指出管道 deadline，尚不能仅凭回调结构断定唯一根因；下一步用可计量的原生 Linux 管道和真实 writer 负载复现/对比，定位哪个检查成本耗尽既有期限。
- 不扩大 `workSeconds=43200`、`dataSeconds=7200` 或 pipe deadline，不跳过检查，不热改远端worker。任何候选须保持 owner/fence、输出文件身份、空间和最终字节核验，并有真实 Linux 子进程、检查成本/吞吐和失败清理测试证据。
- BDD：Given FULL 数据快照中存在单表查询耗时超过 metadata `querySeconds=120`、但小于整体 `dataSeconds=7200` 的真实表，When 通过受限 MySQL 子进程管道读取该表，Then 查询遵守当前整体数据观察截止时间并完整落盘；超过整体截止、预算耗尽、owner变化或输出替换仍拒绝且清理子进程/FD。
- 只读远端收尾材料进一步限定失败点：`payload/database.sql.gz` 在 `2026-12-13T20:57:47.921Z` 已形成 7,861,038,801 字节；`scratch-after` 所有 387 个文件中最晚写入 `2026-12-13T21:10:10.599Z`；`semantic-capture` 4954 个文件早在 `20:03:05.945Z` 前完成。首个错误码只来自 `worker-failure.json`，没有 captureStage。结合 `_capture_database` 顺序，已成功完成数据库导出和 `SOURCE_DATA_BEFORE`；故此次管道 deadline 更可能位于 `SOURCE_DATA_AFTER` 的分表语义核验，而不是 FULL SQL dump。分表查询启动/结束、源 owner 与磁盘检查的总成本，以及 7200 秒 dataSeconds 子 deadline 都可能解释耗时；artifact mtime 不能区分它们。由此，前一条 `_Writer` 优化尚不能宣称修复此次根因。
- 分析限制：当前只读 `inspect-capture-failure.cjs` 对失败文档仅保留 failureCode，误省 `diagnostic.captureStage`。下一步修正脱敏字段提取，再按 `scratch-after/<table-index>` 的最后完成表与远端只读进程/日志证据定位末次查询。未取得 stage 证据前不提交当前优化，也不重跑备份。
- 更正上述入口：补读 `worker-failure.json` 后明确 `diagnostic.captureStage=SOURCE_DATA_ENDPOINT`。代码显示该阶段只运行两个 Docker/API 只读观察命令（MinIO inspect 与 `ip -o address show`），均各有 5 秒上限；这与 source-capture 的 4868 秒不符，且 `scratch-after` 仍持续写入。说明阶段字段记录在准备/材料阶段后没有随 protected capture 动态更新，是静态标记，不足以定位实际发错的子调用。`semantic-capture` 4954 个文件早已完成，gzip dump 于 20:57:47Z 完成，前后数据核验在 21:10:10Z 仍写入，失败约21:12Z；总长耗时来自 source data 后核验或其结束后的对象/物理采集阶段的可能性更高。需要检查 scratch-after 最终文件、semantic manifest与 MinIO payload 是否被 producer 提交，再核验 worker 记录是否有调用上下文；不能再用 captureStage 单字段归因。
- 最终根因定位：`011-source-data.json`（SOURCE_DATA_BEFORE 完成后才写入）不存在，`scratch-after` 有387个表目录和未完成 tokens 临时文件，`012-source-data-after.json` 同样未生成；因此失败位于 `SOURCE_DATA_AFTER`，前置 semantic capture 与7.86GB SQL dump均已完成。单表 `DataMySql.data_query_to_file()` 调用 `self.query_seconds()`，被 `querySeconds=120` 截断；`drain_owned_process` 使用同一个seconds作为pipe deadline，故长单表查询返回 `FORMAL_CAPTURE_PIPE_DEADLINE`。诊断中的 `SOURCE_DATA_ENDPOINT` 是静态标记，不对应实际失败调用。
- RED: 真实 Linux 子进程测试设置 metadata `timeout=1s`、整体数据 deadline=4s、子进程1.4s后写出；修复前 `scripts/tests/test_capture_writer_guard_cost.py` -> FAIL，`FORMAL_CAPTURE_PIPE_DEADLINE`（实际1.099s）。准确复现短 metadata timeout错误应用于长数据stream。
- 根因修复：在 `observe_data` 已建立整体数据deadline时，表内容流按整体剩余deadline（上限仍7200秒）；无整体deadline时仍用原query timeout。schema/metadata查询仍为120秒。相同逻辑同步到备份引擎源文件与 recovery 运行时副本。当前4/4聚焦测试GREEN；还需运行 observer、parent guard、数据证据、package contract回归。
- 单独探索的 `_Writer` 检查成本优化未纳入候选，因为它不是本次失败的已证实根因；对应实现已撤销，当前候选只保留表数据流 deadline 修复。尚未提交实现、发布或重跑备份；等待完整回归与封包验证以及服务器操作前 experience-preflight。
- RED：实际 Linux 子进程测试设置 metadata `timeout=1s`、整体数据 deadline=4s、子进程1.4s后写出；修复前 `scripts/tests/test_capture_data_deadline.py` 返回 `FORMAL_CAPTURE_PIPE_DEADLINE`（1.099s），复现短 metadata timeout错误应用于长数据stream。
- 根因修复：`observe_data` 已设置整体数据截止时间时，表内容流按整体剩余时间（上限仍是已有7200秒）；无整体deadline时沿用原 query timeout。schema/metadata 查询仍为120秒。同步更新标准备份封包源及 recovery 运行时代码副本。
- GREEN：本地既有离线 Python 3.12 Docker 镜像，`--network none` 跑 `scripts/tests/test_capture_data_deadline.py` -> 5/5 PASS：整体预算内长表流、整体期限到期仍拒绝并回收真实子进程及pipe、没有外层deadline时仍保留旧短超时、真实Linux管道数据/guard、标准封包实际包含精确修复源码。`compileall`通过。标准封包由 `build_variants.standard_sources() + safe_fixes()` 实际构造并核对修复SHA/字节。
- Git检查：源码历史行尾为CRLF并原样保留；普通 `git diff --check` 将CR误判为尾随空格。使用 `git -c core.whitespace=cr-at-eol diff --check` 按已知行尾合同复核，预期通过。

## 2026-12-14 运行代次安装阻塞复核

- 只读命令：`node doc/tasks/20261213-prod-backup-restore/inspect_live_engine_metadata.cjs`；观测时间 `2026-12-13T22:58:35.797426Z`。正式 `.57` 根路径 `/var/lib/docker/intruoyi-data/spug-intruoyi-57-safe-20261024-v1`，活跃控制 PID `2644`，配置 pin SHA `ed7eda130af46c4fd16c5f8798dc4d97210fd6c685757da720e81739f17ab4ed`，引擎路径 `engine-convergence-2e2bbc1`，`engineSelectionRef=common-engine-minimal-unified-20261015-r1`。运行模块 SHA `af143e1704e6bb56a49dd03648bf2c39fae0ae14528c5b19fc62eca3531d87a2` 与 Git 提交 `2d68f6faafae722a1965d97fe823e3ae840c86d6` 的模块 SHA 一致。
- 同一轮只读 Spug 页面检查 `inspect_live_spug_ui.cjs` 于 `2026-12-13T22:58:37.543Z` 返回 selections HTTP 200、未发送 POST，页面无错误。该检查不构成备份提交或安装验证。
- 当前候选 `6de8e86f` 的标准构建包含154成员；线上登记包为147成员。`main_program_control_upgrade_plan.py` 将语义变更文件固定为 `control/recovery_control_restore_catalogue.py`，不接受 `formal/formal_data_evidence.py`。旧 `install_source_control.py` 硬编码 `root/engine`、指定旧控制配置和 unit，与当前 `engine-convergence` 活跃配置不相符。禁止用候选全包覆盖或改旧 planner allowlist 绕过审批合同。
- 旧升级路径已按证据弃用：现有 planner 只允许其它语义模块，旧 installer 绑错引擎代次；未修改该 allowlist，也未向服务器写入。
- 规划器适用范围澄清：`main_program_control_upgrade_plan.py` 产出 `MainProgramConfigurationInstallationPlan/v2`，固定三主机及主程序配置文档/连接项的合同；不规划独立 `.57` 来源备份引擎包，也不激活 `spug-intruoyi-source-57-20261105.service`。本任务不得放宽或伪造该 planner 的输入，而由 `install_engine_successor_remote.py` 提供来源专用事务：固定正式服前驱147成员包摘要、完整成员集合、仅 `formal/formal_data_evidence.py` 变化、运行配置/owner pins及唯一来源服务；恢复目标注册等配置投影须保持不变。此为新增的来源引擎安装合同，不是绕过主程序 planner。
- 计时口径仍按每次真实 UI 点击的 UTC 与 `perf_counter_ns`、以及原生回执阶段起止时间记录。直到修复进入实际运行包并验证 SHA/进程路径前，不开始新的计时操作。

## 针对现役 convergence 代次的升级实现与回归

- BDD：Given线上完整147成员标准包、活动control/owner配置与进程环境已固定；When构建successor并暂存；Then仅`formal/formal_data_evidence.py`变化，其余146个payload成员逐字节不变，生成包manifest和入口文件身份自洽，旧engine/config保持原样。
- BDD：Given新引擎暂存或`control/repository/recovery --check-imports`任一步失败；When尚未激活；Then不碰systemd。若切换后服务/HTTP/运行文件校验失败，则删除本任务唯一drop-in、daemon-reload、重启原服务并核原PID路径/原配置pin/HTTP。
- 只读核验脚本 `inspect_engine_upgrade_basis.cjs`：`2026-12-14T01:06:15.455447Z` 实测服务PID2644，unit `spug-intruoyi-source-57-20261105.service` active，LimitNOFILE=65536，drop-in链已盘点；活动配置与owner pin校验通过，`engine-convergence-2e2bbc1/package.json` 为147成员、manifest摘要`df94c7c4…`。备份模块线上SHA `af143e17…`，control/repository/recovery entry SHA均`de1a6731…`。完整源配置路径和运行环境摘要只投影允许字段，不输出credentials。
- 来源标准包只读导出为 `ops/backup_engine/baselines/backup-restore-standard-convergence-2e2bbc1.tgz`，本地SHA256 `159e318c27d7e3ead59b091f0424ea08193fe5e43b262baf22988d90ea7a1441`；脚本校验了远端package.json原文件SHA、147个文件逐项SHA与compile后再传回本地。没有服务器写入。
- RED：`test_engine_successor.py` 先出现恢复入口 import 问题：直接无服务PYTHONPATH启动`recovery_entry.py`报`No module named jsonschema`；读实际systemd进程`/proc/2644/environ`后通过同环境重新运行，`recovery --check-imports`返回0，证明是验证命令缺少实际运行环境，不是服务器依赖缺失。离线Windows site-packages在Linux容器不能代替服务器运行时，未安装或引入替代wheel。
- GREEN：离线Python3.12 Docker（network none）`python -B scripts/tests/test_engine_successor.py` -> 6/6 PASS，覆盖真实基线包解析、147成员精确闭包、一个文件变化、旧提交期限RED、新提交超时内写出、超整体期限仍拒绝、控制/repository入口import、owner/config重绑定及unknown path/错误pin拒绝。
- GREEN：`python -B scripts/tests/test_source_successor_install.py` -> 4/4 PASS，覆盖O_EXCL新引擎暂存、旧内容保持、符号链接/路径逃逸预拒绝、激活后验收失败精确撤销自有drop-in并恢复旧服务、成功不回滚。
- GREEN：Python3.12 `compile(...)` 检查五个实现/测试/远程事务文件 -> PASS。写入代码前先执行过测试，失败点为升级模块缺失；针对测试暴露的配置pin字节、PYTHONPATH列项、package路径边界和恢复回滚顺序逐一修复后转绿。
- GREEN：复核远端配置重绑范围后，将递归整个control config的重写收敛为只重绑当前source owner、`programPins`、`environment.PYTHONPATH`；其余恢复目标注册和服务配置通过canonical投影相等断言保持。隔离`python:3.12-bookworm`（`--network none`）运行 `python -B scripts/tests/test_engine_successor.py` -> 6/6 PASS，`python -B scripts/tests/test_source_successor_install.py` -> 4/4 PASS，compile五个实现/测试/远端事务文件 -> PASS。2026-12-14本地复核，未连接或写入服务器。
- 当前阶段结论：本地安装事务构件与配置最小化验证完成；专属release worktree构建、远端准入/安装及六步真实备份恢复尚未执行。不得把本地测试结果记为线上安装或六步完成。
- 尚未做release worktree构建或服务器写入；上述验证只证明本地构造器/安装原语及实际旧运行依赖路径可用。实际stage、新PID、HTTP和NAS/容器保持须由下一阶段部署回执证明。

## 临时发布 worktree 记录

- 修复来源引擎最终安装：操作窗口 `2026-12-14T03:23:43.801Z`–`03:24:06.168Z`，客户端总耗时 `22367.1406ms`；远端receipt于`03:24:04.556198Z` PASS。前驱PID21779、新PID7662；engine `engine-convergence-successor-6de8e86`；候选SHA `5e31f8675fdd0f7a49cd604fe20e03db6a92f05e9587a3f961adb7c46738460e`，manifest `e643d1a32afa96759e3c1d5a6a1612cecf892729da672c0b703165f022b7e1ed`，147文件，修复模块SHA `04baaef12596c43344d20d4cbdf34c420fab9cf1c496f0ea2f2184ab5b54069e`；control/owner/drop-in pins均回执。业务容器与NAS/保护挂载未变。
- GREEN：安装后独立核验 `inspect_engine_upgrade_basis.cjs` 于`03:24:53.946202Z`确认新engine manifest与文件SHA、活动配置/owner/PYTHONPATH指向新代，直接来源 selections HTTP200、fullReady=true、history无错、21父链/23恢复点；门禁 `03:24:41.883789Z` PID7662 active，无worker/锁冲突/恢复预约，backend/frontend running且restartCount0，fstab/挂载保持；真实UI核验`03:25:00.252Z`无非登录POST。旧失败保留。`.59`fresh ref仍不存在，恢复门禁未通过。
- GREEN: experience-preflight -> PASS（新的FULL备份，仅此操作）。修复模块已核对在真实active进程并由authenticated UI selections验证fullReady=true；无活动worker/排他锁冲突，backend/frontend稳定；原失败操作终态FAILED_RETAINED且source restoration成功，未复用失败点；FULL后必须另做一次目标准备。NAS保持只读保护，未向备份服恢复。

- 最终安装器提交 `1c3e6f0e` 修复监听等待和精确残留接管；再收紧提交 `35a471f7` 将 package.json 也纳入暂存逐字节合同。新worktree `C:\SpugHandoff\release\engine-source-runtime-successor-35a471f`，目标 `35a471f7a7f689ed0650003ae10cc45b919d819d`，detached且干净；独占标准包SHA仍 `5e31f8675fdd0f7a49cd604fe20e03db6a92f05e9587a3f961adb7c46738460e`，147成员，sourceCommit `6de8e86f`。8/8 Node测试通过，远端validate-only `03:20:18.289Z`至`03:20:19.666Z`、1376.5896ms PASS。
- GREEN: experience-preflight -> PASS（本次安装，不涵盖恢复）。03:21:04.784515Z现场PID21779为旧engine、无来源worker、源锁空闲、无恢复预约、backend/frontend running restartCount0，fstab及NAS/数据盘挂载指纹保持；残留候选engine/config存在，当前事务会在同一排他锁内核旧进程身份及候选包/manifest/owner/control精确字节再接管。03:21:20.406Z真实UI仍证明source fullReady、21父链/23恢复点、无非登录POST；.59 fresh ref缺失，恢复仍阻断。

- 第三次安装尝试 `2026-12-14T02:59:25.552Z` 至 `02:59:38.782Z`，13229.1003ms，新增代次已写入后切换服务，随后客户端错误分类显示 `SSH_UNREACHABLE`。只读观察 `03:00:37.699637Z` 显示服务已回旧引擎但PID为21779，旧进程身份正确，专属drop-in不存在；successor engine 目录存在7项、config目录2项，属于失败后保留的暂存文件。现场不触碰这些材料，事务下次只允许按候选逐字节相等和旧服务精确身份接管清理。
- 根因定位：重启后立即发HTTP selections，监听端口短暂拒绝连接，导致事务rollback；旧汇总器将Python `urllib.error.URLError` 中的 `[Errno 111] Connection refused` 错误误分类为SSH_UNREACHABLE。已通过测试先RED复现错误类别，再改为只在真实ssh前缀行上匹配传输故障，并对本地异常抽取类型、不回显路径/正文。
- 安装器修复：增加最多30秒的本机listener等待；失败恢复时若旧PID/config仍准确，可核候选147包文件和单一repository配置逐字节相同后删除该次遗留engine/config；差异、软链接、活动服务指向不同代次均阻断并保留。该逻辑用真实Linux临时文件和socket测试覆盖。
- GREEN：`test_successor_remote_pythonpath.py` 5/5 PASS（实际PYTHONPATH路径、延迟listener、有限拒绝、精确暂存接管及未知文件拒绝）；`test_remote_failure_summary.cjs` 5/5 PASS（Python HTTP拒绝不再误判SSH）。

- 最终修复worktree `C:\SpugHandoff\release\engine-source-runtime-successor-fb54039`，目标提交 `fb54039f8c428c07201dbfea2fcd3c62ba1c5d3e`，新建detached、无新提交、尚未删除。构建沿用上述离线命令和sourceCommit `6de8e86f`，独占输出 `C:\SpugHandoff\release\engine-source-runtime-successor-output-fb54039`；包SHA仍 `5e31f8675fdd0f7a49cd604fe20e03db6a92f05e9587a3f961adb7c46738460e`。实际事务路径测试RED/GREEN完成。
- GREEN: experience-preflight -> PASS（来源引擎安装范围）。02:57:37Z只读证据证明旧PID/配置及无新代文件；此前完整锁/业务/挂载门禁持续有效，真正写入前事务仍获取独占锁、核旧配置及来源readiness；修复只涉及已复现的本地路径表达式，包内容不变。恢复仍被`.59` freshness阻断。

- 第二次远端安装 `02:56:13.133Z` 至 `02:56:25.086Z`，11952.1377ms，退出1。停止重试后直接测试实际安装器PYTHONPATH代码块：`test_successor_remote_pythonpath.py` RED复现 `TypeError: can only concatenate str (not "int") to str`，原因是 `len(str(OLD_ENGINE)+1)` 括号错误；GREEN改为 `len(str(OLD_ENGINE))+1` 后1/1通过。错误发生在任何mkdir前。更正先前推断：目录不存在只能证明无遗留，不能证明执行过清理或回滚；旧PID始终2644且无专属drop-in，未激活新服务。02:57:37Z只读现场再次确认原状态。
- BDD：Given实际安装器读取合法的旧PYTHONPATH，When构造新路径，Then仅引擎前缀变化、第三方依赖路径保留，且无TypeError；测试直接执行实际事务源码中的该块，避免只测试辅助实现而漏掉部署路径。

- 最终诊断工具worktree `C:\SpugHandoff\release\engine-source-runtime-successor-77e8157`，目标提交 `77e815731dc7cdd8c7ee6ecbd850b843d41417b8`，干净detached。7/7 Node回归和执行器语法通过；同样隔离构建命令/修复sourceCommit生成821975字节候选，包SHA `5e31f8675fdd0f7a49cd604fe20e03db6a92f05e9587a3f961adb7c46738460e`。输出目录 `C:\SpugHandoff\release\engine-source-runtime-successor-output-77e8157`。无新提交、无需合回、尚未删除。
- GREEN：远端validate-only `2026-12-14T02:55:33.124Z` 至 `02:55:34.457Z`，`1332.6782ms`，PASS；147成员、唯一模块变化、manifest和sourceCommit完全匹配。
- GREEN: experience-preflight -> PASS（仅再次执行来源安装事务）。刷新 `2026-12-14T02:55:43.024102Z`：旧PID2644 active、无worker、锁可用、无恢复预约、关键容器和保护挂载不变；前次失败后的专用engine/config/drop-in均已确认为不存在，旧PID未改变；当前安装器会在任何写入前再次持锁核认证selections与旧配置。`.59`fresh target缺口仍只阻塞恢复。

- BDD：Given Windows工作区以CRLF检出、Git提交对象以LF保存同一安装器；When 发布执行器校验安装器；Then 只忽略CRLF/LF差异，任何正文变化及裸CR仍拒绝。
- BDD：Given远端执行器失败且stderr可能含路径或敏感文本；When 汇报安装失败；Then 仅返回稳定引擎错误码、异常类型或已知SSH类别，不回显原始stderr。
- RED：首次真实安装执行器在本地 `INSTALLER_COMMIT_MISMATCH` 失败，未启动SSH、未写远端。`git show HEAD:<installer>` 得15274字节，CRLF checkout得15503字节；逐字节比较失败而CRLF归一后完全一致，确认是Windows换行导致的假阴性。
- RED：首次远端安装请求客户端耗时 `16065.6698ms` 并返回笼统 `REMOTE_EXECUTION_FAILED`，缺少可定位类别。随后的只读核对 `02:47:47Z`/`02:47:56Z`/`02:49:43Z` 确认旧PID2644保持active、锁可用、无业务/恢复变化，目标engine/config/drop-in均不存在，说明事务未留下部分代次；异常类别尚未知，因此不盲目重提。
- GREEN：以Node内置测试验证LF/CRLF等价、正文编辑拒绝、裸CR拒绝；修复后需在新的干净release worktree通过完整validate-only后才重试安装。

- `C:\SpugHandoff\release\engine-source-runtime-successor-3b768b9`：最终安装工具提交 `3b768b968e00e39dd4b8b715d175804b2aac4b7b`；干净detached worktree。构建命令 `docker run --rm --network none -v <worktree>:/src:ro -v <unique-output>:/out -w /src python:3.12-bookworm python ops/backup_engine/source_successor.py --commit 6de8e86f6f1f843b2f7cbcc7716163f70625fea7 --output /out/backup-restore-standard-successor.tgz`；输出 `C:\SpugHandoff\release\engine-source-runtime-successor-output-3b768b9\backup-restore-standard-successor.tgz`，147成员，唯一改动 `formal/formal_data_evidence.py`，包SHA256 `5e31f8675fdd0f7a49cd604fe20e03db6a92f05e9587a3f961adb7c46738460e`，manifest SHA256 `e643d1a32afa96759e3c1d5a6a1612cecf892729da672c0b703165f022b7e1ed`；未产生提交，未合回 `int_main`。最终安装器源码与提交字节一致，worktree clean。
- GREEN：离线 `python:3.12-bookworm --network none` 回归 `test_engine_successor.py` 6/6 PASS、`test_source_successor_install.py` 4/4 PASS；`node --check execute_engine_successor_remote.cjs`、CRLF-aware `git diff --check` PASS。
- GREEN：`node --test test_committed_source_identity.cjs` -> 3/3 PASS（CRLF等价、源码正文变化拒绝、裸CR拒绝）。
- GREEN：`node --test test_remote_failure_summary.cjs` -> 4/4 PASS；既有引擎错误码原样分类，未处理Python异常只暴露异常类型，SSH只暴露预设类别，任意stderr不回显。
- 最终封包重建于新 worktree `C:\SpugHandoff\release\engine-source-runtime-successor-af2fdc1`，目标提交 `af2fdc1b70e8add96ba18a8a3caa75f9189f2120`，干净detached；构建输入仍为修复提交 `6de8e86f6f1f843b2f7cbcc7716163f70625fea7`。输出路径 `C:\SpugHandoff\release\engine-source-runtime-successor-output-af2fdc1\backup-restore-standard-successor.tgz`，147成员/仅一模块变化，包SHA256 `5e31f8675fdd0f7a49cd604fe20e03db6a92f05e9587a3f961adb7c46738460e`。新 worktree `node --test` 3/3及`node --check`通过、工作树clean。
- GREEN：最终 worktree 中远端validate-only 于 `2026-12-14T02:45:04.200Z` 至 `02:45:05.632Z`，客户端 `1431.6333ms`，远端PASS，包/manifest/修复提交与预期完全一致，无服务器写入。
- GREEN: experience-preflight -> PASS（仅来源引擎安装）。二次门禁 `2026-12-14T02:45:27.503699Z`：旧来源PID2644 active、无worker、锁可取、无恢复预约、backend/frontend running且restartCount=0、fstab及保护挂载指纹未变。真实Spug UI重核于 `02:45:43.242Z`：来源验证成功、21 parent chains、23 recovery points、无非登录POST；`.59`目标仍未fresh，不能恢复。首次执行器失败仅发生在本地，远端无连接/变更。因此现有安装动作可继续；这项PASS不授权/解除之后的目标恢复门禁。
- GREEN：远端 `node doc/tasks/20261213-prod-backup-restore/execute_engine_successor_remote.cjs` validate-only 于 `2026-12-14T02:37:29.469Z` 开始、`02:37:30.872Z` 结束，`elapsedMs=1402.0822`，PASS；远端独立解包确认 package SHA `5e31…460e`、manifest SHA `e643…1ed`、147成员、单模块变更及 `successorCommit=6de8e86f…`。该调用仅读取包经stdin验包，没有创建/写入服务器文件。
- GREEN: experience-preflight -> PASS（仅本来源引擎安装动作）。`probe-successor-install-gate.cjs` 于 `2026-12-14T02:37:42.992658Z`：服务active、旧PID 2644符合、无来源worker、source lock可独占获取、无active restore reservation、backend/frontend running且restartCount=0、fstab SHA `69fb…2b7b`，CIFS/NAS及数据盘挂载现场可见。真实UI来源核验 `inspect-live-source-readiness.cjs` 于 `02:37:59.287Z` 完成：Spug connected/ready、submit启用、未发非登录POST；正式来源唯一行 `fullReady=true`、history无错、21 parent chains、23 recovery points。原失败操作仍为 `FAILED_RETAINED` 且 `source-restoration.restored=true`。`.59`当前未纳入来源fresh target refs，故恢复仍保持阻断，必须在正式备份成功后重新用UI准备并重新验fresh ref。安装操作只会更新 `.57` 来源控制服务；不触及Docker业务容器定义或NAS数据。

- `C:\SpugHandoff\release\backup-engine-full-stream-6de8e86`：目标提交 `6de8e86f6f1f843b2f7cbcc7716163f70625fea7`；构建入口 `python ops/backup_engine/build_variants.py --output-directory <独占输出目录>`；验证 `python -B scripts/tests/test_capture_data_deadline.py`（离线 Python 3.12 容器实际运行5/5）及编译/包成员源码摘要检查；候选标准包 SHA256 `be0487cb85a1677ef2aeb45d0dd6d2e93fe8b7d8cc3f463806c6cf7ecb6c1572`。worktree 未产生新提交，未合回 `int_main`，当前因任务受阻仍保留，尚未删除。
- `C:\SpugHandoff\release\engine-source-baseline-2e2bbc1`：目标提交 `2e2bbc19142873184f7c7617a4978220cbf5bac2`；构建入口同上，standard-only 输出在 `C:\SpugHandoff\release\engine-build-2e2bbc19\candidate\backup-restore-standard.tgz`，包 SHA256 `31f58cf283edda614bcd3f92c8fa4904acd3cc369b56a7211f82c912e641a037`。仅用于只读对比，未产生新提交、未合回 `int_main`，当前保留以待任务 closeout。
- `C:\SpugHandoff\release\engine-source-baseline-2d68f6f`：目标提交 `2d68f6faafae722a1965d97fe823e3ae840c86d6`；仅用 `git show <commit>:ops/backup_engine/formal/formal_data_evidence.py` 与 `...ops/recovery/formal_data_evidence.py` 核代码基线，无构建；未产生新提交、未合回 `int_main`，当前保留以待任务 closeout。
- `C:\SpugHandoff\release\engine-source-runtime-successor-20261214`：目标提交 `ed9006b642082f7d521db01781793e97afbaa15b`；构建命令 `docker run --rm --network none ... python ops/backup_engine/source_successor.py --commit ed9006b642082f7d521db01781793e97afbaa15b --output /out/backup-restore-standard-successor.tgz`；输出在 `C:\SpugHandoff\release\engine-source-runtime-successor-output-20261214\backup-restore-standard-successor.tgz`，包SHA256 `b38244d88e805b5f2bb1e95c9341341ec652d1ed26cef1cdbf03f8e053026203`，147成员，仅指定模块变化。验证：successor 6/6、安装4/4、逐成员字节差异和manifest验证通过。未产生新提交，未合回 `int_main`；worktree保留供本次安装验收，尚未删除。
- 上一候选失效更正：`source_successor.py --commit` 字段是被修复的来源代码提交，不是构建/安装工具提交；上一命令误传 `ed9006b6`，导致 `successorCommit` 与安装器固定期望 `6de8e86f` 不一致。该包不符合 lineage，虽然本地147成员差异验证通过，也不得安装。后续新release worktree HEAD固定为最终工具提交，构建参数仍使用已验证修复提交 `6de8e86f6f1f843b2f7cbcc7716163f70625fea7`；远端 `--validate-package-only` 必须通过后，方可记录安装前 experience-preflight。
- 以上worktree均为干净 detached状态；没有新提交待融合。受阻任务尚未进入 `ready_for_closeout`，因此不删除它们，也不改动主 `int_main` 工作区。

## 2026-12-14 修复后 FULL 运行跟踪

- 通过真实 Spug UI 提交本轮修复后的 FULL：operationId `smallapp-d184025cf5154f849ef325f7c1672fd4`，点击时间 `2026-12-14T03:27:58.009Z`，HTTP 202；operation createdAt `03:28:16.942568Z`。未重复提交。
- 原生 `archive-admission`：`03:28:28.755628Z` 至 `03:28:29.749271Z`，耗时 `0.994s`，SUCCEEDED。原生 `source-capture` 从 `03:28:29.751217Z` 开始；截至 `03:43:05.361879Z` 累计 `875.610662s`（14分35.610662秒），仍 RUNNING，没有 `finishedAt`，因此最终阶段时长待终态补记。
- 原生事件时间：source preflight `03:28:35.728792Z`；capture dependencies verified `03:28:40.120651Z`；已复用镜像导出 `03:28:54.060330Z`（耗时 `13.877s`）；配置和镜像完成 `03:28:54.069590Z`；writer 停止且数据库 fenced `03:28:58.639572Z`。Spug进度仍为 RUNNING / `ORIGINAL_OWNER_RESULT_NOT_READY`，原始 worker 仍在运行；`worker-failure.json`、`terminal-result.json`、`source-restoration.json` 尚不存在。不得据此判失败或人工启动数据库/应用 writer。
- 只读服务器快照 `03:43:05.361879Z`：capture staging `4,987` 个文件、`10,569,059,795` 字节，最新文件 mtime `03:43:05.302052Z`；worker PID `2312` 仍存活，source control worker PID `1438`、capture entry PID `2084` 仍在。文件和worker均显示采集仍推进。Spug之外无重提或写入动作。
- 查询/等待成本：登录后单次 UI 只读状态轮询约4–5秒；截至 `03:43:05Z` 持续等待 `15分07.352Z`（自真实按钮点击起），精确备份原生耗时仍以 `source-capture finishedAt` 和 outer operation 终态为准。未将轮询时间误记成原生步骤耗时。
- `2026-12-14T03:48:41.553600Z` 复核：仍 RUNNING，capture staging `4,987` 个文件、`10,890,601,860` 字节，最新文件 mtime `03:48:41.592503Z`；PID2312仍存活且CPU累计约50.2%，采集继续有文件更新。source-capture运行 `1,211.802383s`（20分11.802383秒），UI单次查询耗时约5秒；未出现失败/终态/来源恢复记录。
- `2026-12-14T03:58:37.362310Z` 复核：仍 RUNNING，capture staging `4,987` 个文件、`11,459,475,045` 字节，最新文件 mtime `03:58:37.515992Z`；PID2312仍存活且CPU累计约52.9%。source-capture运行 `1,807.611093s`（30分07.611093秒），未出现失败/终态/来源恢复记录；远端 operation 目录约1,643个文件，含递增编号的同一operation查询记录，待FULL终态后处理退避优化。
- `2026-12-14T04:01:53.943696Z` 复核：仍 RUNNING；capture staging `4,987` 文件、`11,937,942,531` 字节，最新文件 mtime `04:01:54.120797Z`；PID2312仍运行，CPU累计约53.1%。source-capture运行 `1,944.192479s`（32分24.192479秒）。轮询查询累计约5秒，无失败或来源恢复终态。
- `2026-12-14T04:08:00.157088Z` 复核：仍 RUNNING；capture staging `4,987` 文件、`13,183,149,613` 字节，最新文件 mtime `04:08:00.317884Z`；PID2312仍活动，CPU累计约54.1%。source-capture运行 `2,370.405871s`（39分30.405871秒），无失败终态；operation目录至少2,153文件，轮询终端达到 `capture-query-418`，原生0.25秒轮询持续在留下一对/多条小记录。
- 该轮询收敛实现已单独提交：`75af2371736095153665d798452b812bd8c244a3`（只含 `ops/backup_engine/standard_fixes.py` 与 `scripts/tests/test_capture_data_deadline.py`）；正式 FULL 仍由原不可变 engine 运行，完成前不切换。
- `2026-12-14T04:28:37.136833Z` 复核：FULL仍RUNNING；source-capture `3,607.385616s`（60分07.385616秒），capture staging `4,987`文件、`17,590,698,553`字节，PID2312运行且CPU累计56.2%，最新文件 mtime `04:28:37.321814Z`；operation目录 `3,273`个文件，查询已到至少562。尚无failure/terminal/source-restoration证据。
- `2026-12-14T04:40:26.682119Z` 只读诊断：source-capture `4,317s` 左右仍RUNNING，采集目录约18.153GB已停写约9分钟；worker PID2312仍等待子进程输出（`do_epoll_wait`），其正式 `docker exec ... timeout ... mysql ... --quick` 子进程仍存活，参数显示距离全局数据期限约6,686秒。此证实长时间段位于一条FULL数据库数据查询内部，活动进程没有失败/终止；原120秒表级超时已由代码修复为沿用全局data deadline。本查询尚无数据输出，所以保持跟踪并等待原流程终态，不手工干预数据库。
- `2026-12-14T04:42:43.467539Z` 只读快照：新的 scratch-after 数据文件（含表编号153与48）已出现，暂存 `5,323`文件/`18,171,494,015`字节，最新 mtime与观察时间吻合；之前等待的mysql子查询已返回，采集worker仍活跃。查询等待约从04:31:52到04:42:43（约10分51秒，起始取剩余deadline反推，仅作估算）；精确单表时长待原生子事件/终态可证时补记。
- `2026-12-14T04:45:15.033732Z`：Spug仍RUNNING；capture staging `5,401`文件、`18,297,661,571`字节，worker PID2312继续产出，mysql子进程又开始另一条数据查询，剩余全局data deadline约6,415秒。source-capture累计 `4,005.282515s`（66分45.282515秒）。原操作未报错。
- 发现并修复内部轮询命令记录膨胀：真实 source package 的 `common/repository_minimal.py` 在子进程返回 `TERMINAL_UNKNOWN` 后每0.25秒启动一次同操作查询，约1小时可累积数千条小记录。当前活动服务已加载不可变旧 engine，不能热改；改动仅在本地候选，为后续安全切换准备。BDD：Given原采集 operation仍未终结且 deadline 尚未到，When wrapper 查询同一 operationId，Then按1/2/4/8/16秒上限退避并尊重原deadline，仍不重复采集；原操作终态/身份验证不变。RED：加入标准包构造断言后运行 `python -B scripts/tests/test_capture_data_deadline.py`，因标准包仍含0.25秒轮询而1项失败（其余5项通过）。GREEN：在 `ops/backup_engine/standard_fixes.py` 的最后阶段对不可变标准包应用单点上下文变换，在 `scripts/tests/test_capture_data_deadline.py` 加入标准包断言；Python 3.12 Linux容器离线重跑该文件6/6通过，三文件源码compile检查通过。试跑 `test_backup_variants.py` 因该测试需pytest且当前离线镜像未安装pytest而失败；未安装新依赖。`compileall` 的第一种检查因只读挂载无法写pycache失败，改为不落盘的内存 `compile()` 检查通过。候选仍须另做真实Linux query 行为回归和包安装/运行态验收，不能据此宣称已部署。
- 2026-12-15 只读复核活动来源捕获配置与新接线RED记录：PID 7662 的engine、package、control/owner pins匹配，活动来源owner指向release-specific capture config SHA `dfe01a035725a0f5055a29a4676bbc002e7c3b7cc0f81ede6cfb0ae496a3eecd`，行预算为10,000,000；新增测试以9项中1失败、2错误确认旧实现没有使用真实预算入口。远端未写入。
- 2026-12-15 第二个RED确认冻结standard包 `formal/minimal_capture_support.py` 仍把真实capture配置的 `dataMaxRows` 卡在10,000,000；candidate即使owner引用50M capture仍会以 `MINIMAL_LIMITS_INVALID` 拒绝。已将正式包候选最小扩为两个必要入口：`formal/minimal_capture_support.py` 接受50M，`formal/formal_data_evidence.py` 执行50M数据行处理。第二轮RED为 `test_engine_successor.py` 10项中3失败，分别复现配置入口拒绝、包成员变化期望不符和安装器仍只认单模块；其余7项通过。
- GREEN：`test_engine_successor.py` 10/10（包含真实冻结包validate_job以50M预算通过、原包以`MINIMAL_LIMITS_INVALID`拒绝），`test_capture_data_deadline.py` 8/8，`test_source_successor_install.py` 4/4；两份Python事务/构建文件内存compile PASS，执行器及只读检查Node语法PASS，`git -c core.whitespace=cr-at-eol diff --check` PASS。candidate约束更新为只允许两个行预算模块变化，其余145个成员仍必须逐SHA匹配活动e643 predecessor。尚未提交/构建/安装；远端仍未写入，六步FULL未重跑。
- 2026-12-15 第二轮只读准入/TDD：新增测试先RED：`test_engine_successor.py` 12项中10通过、1失败、1错误，证实原 `--validate-package-only` 没有读取活动前驱，安装器也未将两个变化模块限制为精确阈值改动。修复 `verify_successor_contents`：对活动e643包的147成员逐项比较；非白名单145项原字节不变；`formal/formal_data_evidence.py` 的三处行阈值和 `formal/minimal_capture_support.py` 的一处capture阈值只能做10M→50M精确替换。validate-only现在回报活动PID及control/owner/capture/package pins；安装在清理暂存与首次写入前再次读取活动整代并确认无变化。
- GREEN：Linux Python 3.12离线 `test_engine_successor.py` 12/12（内部测试耗时14.341s）、`test_capture_data_deadline.py` 8/8（3.772s）、`test_source_successor_install.py` 4/4（0.696s）；两份Python源码内存compile、successor执行器和活动pin读取器 `node --check`、`git -c core.whitespace=cr-at-eol diff --check` 均PASS。本轮未提交、未构建候选、未连接写入正式服、未重启服务、未开始备份/恢复。
- BLOCKER: experience-preflight -> D盘Codex迁移与提交门禁尚不能满足。`docs/worktree-memory.md` 第54-57行要求当前 `C:\Users\...\.codex\worktrees\...` 的提交先迁移到 `D:\IntRuoyiWorktree\` 专属worktree；本机PowerShell `Test-Path D:\` 返回False，`D:\IntRuoyiWorktree` 不存在。当前worktree仍有多任务脏/未跟踪文件，因此未用 `git add -A`、未绕过策略提交、未创建假D盘路径。影响：不能生成本轮实现提交，也不能按发布门禁创建依赖该提交的release worktree候选，后续安装及六步备份恢复未执行。

- 2026-12-15 用户明确指令：去除D盘迁移前置条件，不使用worktree，直接在int_main里修改。只读核实现有主工作区 C:/Users/D01021/Documents/ChatGPT/Maintance，分支 int_main，HEAD 983effaa601925c252024a3f3dd6a9ae6b880b2b；主工作区有并发脏改动和30项暂存删除。本任务目标路径无冲突，仅全局experience-index/request-command-log已有其它改动并予以保留。已将本任务builder/installer/wrapper/tests/baseline/task docs逐SHA复制到int_main，按用户指令去除D盘与worktree阻塞。

- 2026-12-15 直接在 `int_main` 做实现前 RED：离线容器 `python:3.12-bookworm`、`--network none`，只读挂载工作区运行 `python -B scripts/tests/test_capture_data_deadline.py`。8项中2失败、2错误：主恢复数据模块以 `FORMAL_DATA_LIMITS_REQUIRED` 拒绝20M行；真实子进程数据流仍由 metadata query timeout 限制并在1秒报 `FORMAL_CAPTURE_PIPE_DEADLINE`；构造出的标准包仍含0.25秒轮询；标准包正式数据模块没有 deadline 修复。其余4项通过。同期 `test_engine_successor.py` 12/12通过，说明此前候选行预算变更通过但未约束轮询模块。命令无网络、无源码写入、无服务器写入。
- 标准包只读差异核对：`backup-restore-standard-20261021.tgz` 与 `backup-restore-standard-convergence-2e2bbc1.tgz` 都包含 formal data、migration ledger、minimal capture support 与 `common/repository_minimal.py`；两份冻结基线均保留 data/capture/migration-ledger 10M cap 和0.25秒轮询。活动 6de/e643 包在先前安装回执中只变更 data module。迁移账本也使用全库 `max_rows`，因此候选 successor 必须纳入 poll、migration ledger、data evidence、capture support 共四模块；其余143成员与活动包逐SHA相同。
- 2026-12-15 用户指定直接修改现有 `int_main` 并取消 worktree 前置条件，因此构建工具应验证分支和被用到的已提交文件，候选输出写在仓库外的专属输出目录；禁止创建/复用/清理 worktree。本轮代码更改前已补记 BDD、RED 和边界。

### 2026-12-15 续接确认
- 用户明确取消 D 盘迁移前置条件，要求直接在 int_main 修改，不新建 worktree；本轮使用 C:/Users/D01021/Documents/ChatGPT/Maintance，已核分支 int_main/HEAD 983effa。
- 继续同一六步任务，不重启已通过的工作；先完成当前四模块预算/轮询修复的必要验证与精确提交，再安装运行。现有其它任务 staged 删除和未提交文件保留，不纳入本任务提交。
- 当前验证目标：源模块、标准封包、successor 四模块精确变换与捕获配置50M接线一致；高风险远端动作前核原生失败终态、业务已恢复及无活动任务。记录以北京时间展示，原生UTC时间保留。
- 2026-12-15 续接：按用户明确要求取消 D 盘和 worktree 前置条件，直接在现有 int_main 完成修复、必要测试和精确提交；构建读取已提交输入，保留并发修改。前序 session 7491 已收集 test_engine_successor.py 12/12 PASS (14.413s)。

### 2026-12-15 提交来源与无 worktree 执行

- BDD：Given 已核实活动 data module SHA 为 `04baaef12596c43344d20d4cbdf34c420fab9cf1c496f0ea2f2184ab5b54069e`，When 从冻结基线构建四模块 successor，Then 保留活动 deadline 修复的精确原文，仅修改既定行预算和轮询；不放宽安装器。候选45bbee0只读准入失败发生在写入前，根因是builder的两行注释与活动模块的一行注释不同；先用已部署SHA固定测试输入，再修复封包文字。
- BDD：Given 来源 owner 指向本代50M捕获配置，When 安装来源配置代次，Then `sourceProgramPolicies[ref].captureConfigurationPins[ref]` 与捕获配置的同路径、字节数和SHA一致，使程序基准及owner读取同一不可变配置；恢复历史和epoch保持原样。
- RED：在 `test_engine_successor.py` 断言owner/config path与program policy pin一致，离线运行12项出现1 ERROR、1 FAIL：builder未更新policy capture pin，安装器也未绑定新pin。真实UI FULL `smallapp-bbb32960eaf2456d8337a1fcda8fd70a` 于2026-12-15T04:01:38.587220Z失败 `PROGRAM_CAPTURE_BASE_CHANGED`；只读核实活动owner捕获路径为runtime-successor-944d245/capture.json（50M），program policy仍绑定旧10M pin `dfe01a...`，且epoch初始状态仅有READY第0事件。未进入正式数据捕获；原操作保留失败证据。
- 修复：builder `rebind` 与来源安装器同时更新 program policy capture pin；新增一项远端配置代次修复事务，将同一50M捕获文档、owner与policy immutable pin一并写入单独配置目录和新drop-in，保持engine package、restore注册、其余program/epoch policy及业务容器原样。操作有来源锁、无活动worker门槛、配置project、重启后真实selections检查和自有drop-in回退。
- GREEN：离线Linux Python 3.12 `test_engine_successor.py` 13/13 PASS (14.528s)，包含pin修复纯函数真实文档摘要检查；`test_capture_data_deadline.py` 8/8 PASS (3.843s)。尚未安装新增配置代次或再次提交 FULL。
- 配置修复事务 RED/GREEN 收敛：事务提供只读 `--validate-only`，先验证活动engine及147成员SHA、活动control/owner/capture/policy pin、来源selections、排他锁、无worker、无恢复预约、业务容器、fstab及保护挂载，再允许 `--install` 创建一代不可变JSON并切换专属drop-in。纯函数仅重绑owner路径与program policy capture pin。13项测试再次PASS (14.643s)，捕获回归8/8 (3.870s)，远端Python内存编译与Node驱动语法通过。首次调用验证因驱动代码未提交而本地 `SCRIPT_COMMIT_MISMATCH`，未启动SSH；提交后重新预检。
- BDD：Given 用户明确要求 int_main 且其它任务有暂存删除，When 构建/安装本轮 successor，Then 只用明确本次提交的 builder、baseline 和安装器，通过 git show 读输入；不用 worktree，不将并发脏改动打包。安装目录和 manifest 用同一40位源码提交。
- RED：test_engine_successor.py 12项中2错误 (14.875s)，旧安装器没有 configure_successor，validate-only仍硬编码旧提交入口。
- GREEN：安装器由 --source-commit 绑定代次；12/12 PASS (14.585s)。数据deadline/50M/标准封包/轮询回归8/8 PASS (3.835s)，Node身份与脱敏8/8 PASS (90.2808ms)。wrapper Node语法PASS。仅查询正式服：2026-12-15T03:41:42Z 前后端running，源控制PID7662/前驱e643和control/owner/capture pins与原记录相同，未写入远端。
- 删除worktree构建依赖，新增 --build 从已提交Git blob经现有离线Python3.12生成不可变包；输出在C:/SpugHandoff/release/engine-source-runtime-rows-output-<commit7>。安装器按已提交40位SHA验证包和生成独立目录/33z drop-in，保证排序在原32z drop-in之后；变更不覆盖旧代。
- GREEN: experience-preflight -> PASS for read-only real Spug login and original failed FULL status query; credentials use protected config, no business writes. 源前驱身份与前后端running已核。int_main实现45bbee0f已提交推送，构建10108.7306ms，SHA4495d2bd96a3b616e0577a609eb1eb5cfc800288e0d8d7f01682d459d98cd7a8，822061字节；其他30项暂存删除保持。

- 2026-12-15 RED：已部署04baaef模块作为输入后，精确变换用例复现 ENGINE_SUCCESSOR_UNEXPECTED_MODULE_CONTENT_formal_formal_data_evidence.py。GREEN：修复builder注释保持活动原文，离线Linux test_engine_successor.py 12/12 PASS (14.710s)，diff-check PASS。仅builder和测试为本次新增代码，精确内容校验保持。

- GREEN: experience-preflight -> PASS：944d2453 已推送；已提交输入构建5189.799ms，远端只读准入2274.1991ms，147文件/四模块精确变换通过；活动前驱7662及配置pins符合。正式前后端running；安装器在共用锁内检查无活动worker并保持业务容器和NAS身份，仅切换来源控制服务，失败撤回本次drop-in。用户已授权继续修复、部署和六步，本轮不使用worktree。

### 2026-12-15 Spug 空目标准备与恢复计时驱动
- BDD：Given 用户为单次 prepare/restore 明确提供操作编号和本轮恢复点，When Playwright 通过真实 Spug 页面选择正式来源 `.57`、安全模式、空目标模式及备份服 `.59` 并点击确认，Then 同编号只提交一次，提交前先将请求类型、恢复点、开始时刻与单调时钟写入独立任务输出目录；提交回执持久记录 operationId、HTTP/状态及高精度客户端耗时。
- BDD：Given 已存在准备或恢复 operationId，When 运行 `query --kind prepare|restore --operation-id ...`，Then 只执行认证后的 GET 并保存独立查询快照，不调用任何提交/清理/恢复接口。
- 范围：新增任务本地 `restore-ui.cjs` 并只追加本记录；不启动浏览器或连接任何服务器，不运行实际 prepare/restore/query，不提交 Git，不创建 worktree；以 Node 语法检查作为本次验证。
- 计时驱动实现期间误用一个用于参数格式探查的 `query` 命令，导致脚本启动浏览器并对 Spug 发送一次已认证 GET：本机 Spug 返回 HTTP 409 `ORIGINAL_OPERATION_NOT_LOCALLY_RECORDED`，未调用 prepare/restore POST、未创建任务。仅删除该次误生成的本地查询快照；该只读网络调用已如实记录。后续验证仅运行 `node --check`，不再执行 CLI。
- 用法：`node doc/tasks/20261213-prod-backup-restore/restore-ui.cjs prepare --point <本轮FULL引用> --operation-id prepare-<uuid>`；`restore --point <本轮恢复点引用> --target-config-ref <READY返回的spug-empty59引用> --operation-id smallapp-<32位uuid>`；`query --kind prepare|restore --operation-id <原编号>`。写操作先独占创建操作收据，再点击一次；结果未知时按原编号 query，不重提。每次结果保存在 `C:/SpugHandoff/release/sixstep-timed-20261215`；恢复的原生分步时间以 query 返回的 progress 为准。
- `node --check doc/tasks/20261213-prod-backup-restore/restore-ui.cjs` -> PASS；本次不运行浏览器或CLI，不连接环境，不做 Git 操作。

### 2026-12-15 配置修复事务活动进程门禁
- BDD：Given 来源控制服务运行期间存在进程 cwd/命令行属于该来源目录，When 配置修复事务检查活动任务，Then 与现有来源安装事务保持相同合同：来源 worker 必须阻断，控制服务与无关进程不误判为 worker。
- RED：为配置修复远端脚本增加 `test_capture_pin_repair_worker_guard_matches_installer_contract`，离线运行时因脚本缺少 `worker_guard` 而失败；只读同行脚本确认活动 worker guard 应与 `install_engine_rows_successor_remote.py` 一致。
- 远端配置事务最近一次只读准入 `2026-12-15T04:30:36.472Z`–`04:30:46.017Z`（9.5446946s）PASS，正式控制 PID 13895、147成员SHA、selections HTTP 200、无 worker/锁冲突、249业务容器及6个保护挂载；此证据证明当时现场为空闲，不证明当前缺陷门禁可识别活动 worker，因此尚未执行安装。
- RED：新增 `test_capture_pin_repair_worker_guard_matches_installer_contract` 首次运行 `test_engine_successor.py` 14项时因待测 `worker_guard` 不存在而 ERROR (14.881s)，复现遗漏门禁。
- GREEN：按既有来源安装器同一合同提取 `worker_guard`；来源目录中无 `control_entry.py` 的进程阻断，控制服务和无关目录进程通过。离线 Linux Python 3.12 `test_engine_successor.py` 14/14 PASS (14.670s)，`test_capture_data_deadline.py` 8/8 PASS (3.837s)。此前一次测试重跑因测试前缀切分漏掉新函数而 ERROR；改为在 `def no_workers` 前截取定义后全绿。当前只提交本地修复，需推送后重新跑服务器 validate-only；未执行远端安装或FULL。
- 修复已在 `int_main` 单独提交并推送：`626c2d921f55c2473ad39c37ba52c71953c835ad` (`修复: 阻断来源活动备份恢复任务`)。仅提交本任务远端修复脚本、回归测试、执行记录；与工作区内其他暂存删除隔离。
- GREEN: experience-preflight -> PASS（仅正式来源捕获配置pin安装）。`626c2d92`推送后真实SSH只读预检 `2026-12-15T04:41:18.416Z`–`04:41:28.960Z`，10.5426952s，VALIDATE_PASS。PID13895/engine `engine-convergence-successor-944d245`/package `e2dda8cf315b58cd93b3b9a505c2ea8c993d1c2c2780de46e163b36cad4369e3`一致；捕获上限50M；selections HTTP200；worker guard测试已通过且现场无worker；来源锁持有、无恢复预约；业务容器249个、保护挂载6个、fstab SHA与前次相同。仅授权执行配置pin修复，不包含FULL、目标清理或恢复；安装事务会再次持锁核验全部前置条件。
