# 修复后重跑六步发布、备份与恢复

## Goal
接续用户已授权的六步流程，使用修复后同一代码版本完成同步/构建/测试服发布/正式服发布/正式备份/备份服空目标恢复及真实验收。逐步记录原生任务时间、客户端操作时间、重试和等待；失败原件保留，修复根因后从正式入口继续。

## Milestones
- [x] 经验门禁与源/目标当前状态核对（持续更新）。
- [x] 同一 releaseTag 的构建、测试服与正式服发布。
- [x] 经验门禁与来源/目标当前状态核对；确认目标准入缺口并复核当前任务锁。
- [x] 修复 FULL 数据快照单表查询错误使用 metadata 120 秒期限的问题；真实 Linux 子进程回归与实际标准封包源验证通过。
- [x] 运行修复的真实 Linux 子进程定向回归、源码编译及标准包源验证；实现提交 `6de8e86f`。
- [x] 为当前 `engine-convergence-2e2bbc1` 建立只变更一个模块的不可变来源控制 successor 构建、最小配置重绑定及专属 systemd 激活/回滚流程；本地包与真实 Linux 安装原语回归通过。
- [ ] 遵照用户明确指令直接在 `int_main` 修改并从提交构建，不创建或使用 worktree；构建正确 lineage 的候选包、远端只读验包并完成来源安装验收。此前错误 lineage 候选已标记作废，不可安装。
- [x] 部署并以远端文件 SHA 与运行路径确认修复生效：新 PID 7662、修复模块 SHA 与候选 manifest 匹配、authenticated selections HTTP 200。
- [x] 将活动来源 owner 与 `sourceProgramPolicies.captureConfigurationPins` 对齐；第一次新 FULL 在数据采集前因该 pin 不一致失败，保留原失败记录并对齐后重试。
- [ ] 正式服全量/增量备份及父子链确认。
- [ ] .59空目标恢复全量基线并验收。
- [ ] 按既定用户范围清理后恢复完整增量链并验收。
- [ ] 精确计时、任务资源收尾、提交记录。

## Expected Verification
固定单一releaseTag闭环；修复版本由实际标准备份封包加载；正式服原生备份成功；同链恢复操作成功；目标数据库/对象、真实登录与业务页面验收通过。保留NAS及失败证据。

### 当前升级补齐阶段 BDD

- Given 正式服活跃 `engine-convergence-2e2bbc1` 的完整 package manifest、control/owner 配置与运行 PID 均已固定，When 从匹配提交构建仅含已验证 deadline 修复的标准包并经正式安装入口生成不可变新代，Then 旧 engine/配置/pins 原样保留，新 engine 全成员摘要与 package manifest 精确匹配，只有本服务配置指向新代。
- Given 新代文件暂存或入口校验失败，When 安装流程终止，Then 不切换活动 systemd 服务；若切换后运行态验证失败，只撤回本任务专属 drop-in 并恢复旧精确配置，旧失败历史与业务容器保持。
- Given 新 PID 已运行，When 从真实认证 selections 与进程/配置/模块 SHA 复核，Then 服务端实际加载修复后的 formal module，认证选择 HTTP 200、旧 engine/业务配置/容器/NAS身份保持，之后才允许真实 UI 创建新的 FULL。

## 设计约束检查
- 是否引入 fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，使用正式Spug/发布/备份恢复入口。
- 是否存在临时补丁或绕过：否。

## 经验门禁
- Trigger：完整发布、正式服备份及.59空目标恢复。
- Preflight check：命中 `docs/release-agent-checklist.md#增量父输入流检查成本与持续保护门禁`；先核原失败终态和源 writer/数据库恢复、当前实际安装模块 SHA 与 package manifest、原期限和父点保护边界，再做真实 Linux 子进程 RED/GREEN 及标准封包验证。新代安装前核活动 worker/排他锁、完整包成员/摘要、配置 pins，并以实际新进程路径和文件 SHA 验证。
- Blocker：未知终态、任务锁冲突、来源或目标未登记、147成员/本来源引擎单文件allowlist/前驱manifest不匹配、writer/数据库未恢复、父链完整性或数据/对象/业务验收失败。
- Verification：原生操作终态、备份父子链、目标恢复终态、真实数据与附件、登录/health/页面；任何新代都需核实际安装源码和进程路径。
- Forbidden action：不扩大查询/整体期限、不略过 owner/父输入保护、不热改活动 worker、不改写失败历史；不覆盖现存引擎、不修改或绕过主程序升级规划器allowlist、不清理或改写正式 NAS；不用接口/SQL绕过真实 UI 写入。
- Evidence：execution-log.md、UI/原生回执、包与运行文件 SHA、精确客户端计时及脱敏验收摘要。

## Current Status
in_progress。FULL smallapp-b5105098526042b38e8992bb6fb6cd1c 已以 9/9 阶段 SUCCEEDED 完成，耗时 14,084.551024s，point Pin 已独立核实且在 .57/safe UI 可选。回读优化与前驱合同修复提交 fec49599 已推送。用户明确要求取消 D 盘与 worktree 前置条件，直接在 `int_main` 修改和构建，后续均遵守。source successor 安装 worker 门禁修复已提交；09:58:55Z 的安装在新进程绑定检查失败并自动回滚，旧来源服务、业务容器、数据盘和 NAS 保持。根因指向已有`z`*34 policy drop-in 后加载并覆盖`z`*33安装 drop-in；已用`z`*35排序修正并增加检查。逐字段 argv/config pin/解释器绑定也已补齐。Windows targeted 9/9、successor 16 PASS/1 POSIX skip、Linux targeted 17/17 PASS，语法与限定diff检查通过；修复尚未提交/push或远端验包和安装。59空目标准备前置曾通过，但安装修复期间尚未提交 prepare；准备完成前不启动 FULL restore。

### 2026-12-15 NAS 回读重复载荷读取缺口 BDD

- Given 正式 FULL 使用冻结标准包构建的 successor，When successor 发布 NAS 归档并进入 `nas-readback`，Then FULL 专用调用传 `payload_content=False`，跳过普通 payload 文件逐个读取/摘要和前后整树扫描；仍读取并绑定必要的捕获输入、语义引用、manifest 与 payload tree，并保持独立 SMB 连接。
- Given `SmbReadback.verify()` 被其他入口按默认参数调用，When 进行归档回读，Then 默认 `payload_content=True` 继续执行完整内容读回。
- Given NAS 最小回读后开始真实恢复，When 从 FULL 点恢复并验收数据库、附件和登录页面，Then 以真实恢复与业务验收验证载荷；NAS 最小回读记录仍明确标记 payload 内容未验证。
- 设计约束检查：是否引入 fallback/降级/吞异常：否。是否从根因和长期维护角度解决：是，修复 successor 构建和安装器的精确文件合同。是否存在临时补丁或绕过：否；FULL NAS 回读范围明确复用当前 `int_main` 最小路径，恢复验收仍实际消费归档数据。
- RED/GREEN/REGRESSION 证据写入 `execution-log.md`；successor 包测试、远端安装器 allowlist/精确变换测试均覆盖新增回读文件。当前运行中的 FULL 保持其封存包和代码不变。
### 2026-12-14 行数上限失败诊断 BDD

- Given 正式 FULL 实际数据核验已超过当前 10,000,000 行上限且输入/输出均在 16 GiB 内容预算和磁盘预算内，When 通过真实封包执行全库表级数据快照，Then 应完整核验所有行并受明确上限约束；超限、超时、磁盘不足或 owner变化仍须拒绝并恢复来源。
- RED: `test_capture_data_deadline.py::test_data_row_limit_accepts_observed_database_scale` -> FAIL，冻结代码以 `FORMAL_DATA_LIMITS_REQUIRED` 拒绝 20,000,000 行配置。
- GREEN: 本地恢复核验入口与标准 successor 将行上限从 10M 提至 50M；其它字节/节点/时间上限不变。`test_capture_data_deadline.py` 8/8、`test_engine_successor.py` 7/7 PASS。仍须证明下一次 UI FULL 实际生成高于本次失败规模的数据行配置后方可提交运行。

### 2026-12-15 活动捕获配置接线 BDD

- Given 活动标准包 `engine-convergence-successor-6de8e86` 的 owner 通过 `sources[SOURCE].configurationPath` 指向独立捕获配置，When 从真实 Spug UI 发起新备份，Then 控制服务复制该配置到 `request-configurations/<operationId>/capture.json`，且 `limits.dataMaxRows` 必须为 50,000,000，只有证明生效后才允许重跑 FULL。
- RED: 前一候选安装在只读准入前被 `ENGINE_SUCCESSOR_ACTIVE_CONTROL_CHANGED` 拒绝；只读活动配置又确认 owner 无 `dataLimits` 字段而 `configuration/capture.json.limits.dataMaxRows=10000000`，所以已提交安装器调整 owner `dataLimits` 的方案不能使新请求预算生效。
- 经验门禁：只从当前活跃 process argv、control config pin、owner pin、package manifest 和实际 `configurationPath` 构建 successor；仅复制并改动 `limits.dataMaxRows`，新 owner 只变更捕获配置路径及允许的引擎路径。新 engine 包的四个预算/轮询模块按固定文本变换变化，其余143个成员与活动 predecessor逐文件哈希一致；安装后通过真实 UI 生成 request-level capture 配置并核50M。

### 2026-12-15 int_main 标准包收敛 BDD

- Given 冻结标准包仍以 10,000,000 行、短 metadata query timeout 和 0.25 秒 capture 查询间隔运行，When 用 `int_main` 版本构建来源标准包并做真实 Linux 子进程回归，Then 数据行核验上限为 50,000,000，单表查询受包围的数据观察 deadline 限制，捕获查询以指数退避间隔查询同一 operation，且 NAS、字节/节点上限、owner/父链身份校验保持。
- RED：离线 Python 3.12 `scripts/tests/test_capture_data_deadline.py` 8 项中 2 失败、2 错误：行预算拒绝 20M；表流在 1 秒时被 `FORMAL_CAPTURE_PIPE_DEADLINE` 中止；标准包仍有 0.25 秒轮询；标准包数据模块缺 deadline 修复。其余 4 项通过。`test_engine_successor.py` 12/12 PASS，证明候选目前未覆盖轮询代码路径。
- 设计：永久修复源模块并让 `standard_fixes.apply()` 精确改写冻结行预算及标准包轮询间隔；运行 successor 只做冻结前驱上的四模块精确改动。恢复数据、capture配置和迁移账本行上限均 50M；候选其余143成员逐 SHA 不变，只有 data evidence、capture support、migration ledger、repository poll 四模块允许变化。

### 2026-12-15 successor 构建前驱 pin 收敛 BDD

- Given successor builder 与远端安装器来自同一已提交 int_main 版本，When builder 生成候选包，Then manifest.predecessorPackageSha256 必须读取该提交安装器的 EXPECTED_OLD_PACKAGE，并与安装器验包使用同一个值。
- Given 安装器缺少、重复或格式错误的 EXPECTED_OLD_PACKAGE，When builder 解析构建合同，Then 在调用容器构建前 fail fast。
- 设计约束检查：是否引入 fallback/降级/吞异常：否。是否从根因和长期维护角度解决：是，避免 builder 和 installer 各自维护 predecessor 常量。是否存在临时补丁或绕过：否。

### 2026-12-15 安装器活动 worker 门禁 BDD

- Given 来源 control 服务进程、安装器检查进程和可能仍在运行的采集 worker 都位于同一个 source root，When successor 安装器检查进程，Then 只允许精确 control PID 与 `os.getpid()` 返回的安装器 PID，其余命令行包含 source root 或 cwd 位于 source root 的进程都必须阻止安装。
- Given 来源无关的进程，When 安装器执行进程门禁，Then 不阻止该进程且不改变其状态。
- 设计约束检查：是否引入 fallback/降级/吞异常：否。是否从根因和长期维护角度解决：是，只豁免两个精确身份 PID，其他 source root 进程仍统一阻断。是否存在临时补丁或绕过：否。
