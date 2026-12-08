# 项目经验索引

- 前后端流水并行 / buildPipelines / parallelBuildResources / 镜像名额 / 构建进程树：`docs/parallel-build-pipelines.md`。停写前显式资源准入，同版本双分支、单镜像名额；失败停止新阶段并合流全部线程与所属子进程，统一校验封包，运行意图与状态保存同锁。

- 构建备份并行 / prepareTest / 提前停写 / testPreparation / 持久准备预约 / preparation-cancel-required：`docs/test-build-preparation.md`。单一构建owner并行两分支，准备后持续停写；完整绑定和两边成功才升级，未知保留，取消须证明无迁移且原服务恢复，不用通用关闭任务清除责任。

- Playwright浏览器revision缺失 / chromium-headless-shell / CDN代理TLS失败 / 官方重定向 / NO_PROXY：`docs/release-build-preflight-lessons.md#playwright固定浏览器安装与分域代理门禁`。先核固定版本和原进程，按实际官方重定向验证逐域路线；仅进程级调整，整体安装退出0后重跑原失败用例，不换镜像或关闭TLS验证。

- 发布页面源码与实际入口不同 / nginx include alias / reload退出0但旧UI / 工作进程代际：`docs/release-agent-checklist.md#发布页面安装的实际入口门禁`。以nginx实际include、容器内外HTTP和原件摘要定位入口；独立候选保留旧文件，配置检查、进程身份和实际响应共同确认生效，不凭bind挂载或signal成功断言完成。

- 构建包已封存 / buildWorktreeCleanup pending / sourceVerified / 清理观察器 / Docker双角色上下文 / buildTimings / scandir重复属性读取：`docs/release-agent-checklist.md#封存构建包与独立清理状态`。完整来源核验后删除可与后续部署重叠；绑定包双摘要和原删除身份，收尾状态独立展示，异常仍阻断；最终须目录和Git登记均消失。

- 发布保存慢 / SQLite全历史JSON / state_meta / generation / recoveryCheckpointBudgetBytes / 候选容量峰值 / CleanupPending / 删除超时子进程：`docs/release-agent-checklist.md#发布状态增量存储与容量清理门禁`。离线事务迁移与完整历史等值；按实体和日志增量写入，调用者统一只读API；候选空间同设备合并、停写前复查；Windows持久worker等待后代并保存回执，pending只续办原操作。

- 迁移前新表不存在 / prospective-precheck / selected合同 / 新结构合同阶段顺序：`docs/release-agent-checklist.md#迁移前检查与迁移后检查的阶段边界`。完整包摘要始终验证；前检只执行已审定路线合同，迁移后和开放前完整执行，禁止预建表或以局部PASS代替完整就绪。

- 维护worktree生成缓存 / ops/release/__pycache__ / Unknown non-generated build file / Python -B / ignored pyc：`docs/worktree-memory.md#维护工作区python生成缓存门禁`。先核ignored清单及完整派生字节，未知文件保持；精确缓存处理后继续原正式清理器。

- 前后端自动重启 / service_recovery / unhealthy / 持久预算 / 人工停服pause / runtime-operation.lock / sourceLockPath：`docs/service-recovery.md#安装前门禁`。真实健康后显式arm；公共发布锁与原备份epoch共同保护，停服前pause，重启前保存私密日志，未知结果不重放，不清空预算或失败记录。

- 当前数据库契约 / PATROL / APPLIED后漂移 / databaseContract / 迁移后语义检查：`docs/release-agent-checklist.md#当前应用数据库契约门禁`。当前有效契约随固定包发布，迁移后和开放前无条件核验；旧包缺契约不能前向晋级，不修改原包补字段。

- Keywords: 历史登录失败阻断登记, Failed remote effects, register-targets, supersededLoginIncidents -> `docs/release-agent-checklist.md#历史登录失败与登记范围`。只接受同环境更晚完整发布的绑定证明，保留旧失败，不跳过未知迁移副作用。
- Keywords: 打印助手运行期地址, invoiceVoucherPrintAssistantUrl, 分贝通运行时地址, fenbeitongAssistantUrl, public-url, assistant-host, 同包跨环境 -> `ops/spug/release-center/invoice-print-runtime-config.md`。公开与内部地址独立，不改不可变恢复配置或通用包；分贝通接入缺公开URL在远端读取前拒绝。

- 下次发布菜单修复 / 排产工单池 / 5580 / 旧SQL回写 / 菜单现值与账本不符：`docs/next-release-menu-repair.md`；用户已授权下次发布专项修复，构建前核新增前向迁移，保留根级智能排产900120，最终按目标版本菜单合同验收，不重放历史SQL或复制全表。

- Windows执行器安装 / Get-Acl模块加载失败 / File.Replace空备份路径 / 停机前权限探针：`docs/powershell-memory.md#停进程前验证文件原子替换与权限保全`，停止前先实测同运行时原子替换、ACL和原件读回；写后失败核实际成功前缀，不盲目续派。

- 发布页面console非零 / PASS_WITH_OBSERVATIONS / 非关键外部资源 / 验证器主动拦截 / 基础冒烟与业务E2E边界：`docs/release-page-acceptance.md`为唯一判定入口，登录与发布checklist共同引用；未知影响、必要功能失败仍阻断，逐项证据齐全才允许观察通过。
- 各环境IMAGE_TAG自动收口 / runtimeEnvironmentFile / runtime-opening-pending / 无备份配置环境：`docs/release-agent-checklist.md#发布后-image_tag-元数据一致性门禁`。停服前检查显式路径，正常双容器验证后持公共锁原子对齐；失败按绑定原身份续办，不能重派部署或先改标签伪装成功。

- 来源同步 SyntaxError / Python3.6与3.12 / jsonschema依赖环境 / 开放后pending / Docker304 / conhost任务未结束：`docs/release-agent-checklist.md#来源同步运行时与失败续办门禁`。来源stage使用固定来源运行时，正常业务与来源同步分别验收；pending续办只消费原身份尾部，普通执行器无控制台启动。

- 新SQL未登记 / release-sources.json / 旧分类ID990230 / 删除租户历史角色：`docs/release-build-preflight-lessons.md#新sql归宿与旧数据身份预检门禁`。构建前显式运行全量登记测试，目标前核完整菜单身份与有效租户范围，禁止改历史迁移凑通过。
- no-checkout / sparse-checkout误删除 / 稀疏索引为空 / 意外大量D：`docs/worktree-memory.md#no-checkout稀疏索引与提交集合门禁`。先核初始索引与HEAD，再比预期暂存集合；未融合错误不能带到主线。
- runtimeStagingRoots / 原job目录 / 长阶段无更新 / workbench/context / Iconify / ORB / 菜单面包屑同名：`docs/release-agent-checklist.md#发布探针与真实页面验收前置门禁`。按原编号与绑定目录查证，先核副作用，所有资源失败保留来源和验收范围，不把临时探针当正式能力。

- Spug digest 部署后 `.env IMAGE_TAG` 落后 / runtime_env_metadata.py / 运行版本元数据对齐：`docs/release-agent-checklist.md#发布后-image_tag-元数据一致性门禁`。先核同包技术验收、真实双镜像及原标签；使用同一远端锁原子对齐单行，不重启或重派部署。

- 发布后旧容器 / backupSourceBinding / 源机 images.json / 归档版本副本 / 增量附件策略 / integration_worktree_cleanup / 长路径清理重试 / chain重复load：`docs/release-agent-checklist.md#发布来源同步与独立恢复收尾`。正式 reopen 同步来源；恢复用归档版本和固定父策略；已融合工作区使用外置归属回执清理；只去除单次链规划的重复载荷读取。

- NAS 单链接属性 / BACKUP_EPOCH_REGULAR_SINGLE_LINK_REQUIRED / 开前 nlink2 打开后1：`docs/release-agent-checklist.md#nas-元数据打开后单链接校验门禁`。只读记录同一文件完整路径/FD时序；开后FD、读后FD及最终路径仍强制单链接，开前后全部原身份/时间与内容pin保持。禁止重试预热、改历史元数据、放宽真实硬链接或修改挂载缓存。

- 历史归档保护 / REPLACEMENT_PROTECTED_ROOT_REQUIRED / REPLACEMENT_STORAGE_MOUNT_AMBIGUOUS / autofs / CIFS叠层 / 隐藏子挂载：`docs/release-agent-checklist.md#历史来源归档与叠层挂载保护门禁`。原 target 保持，按已绑定 source 扩大保护；同路径叠层用实际 O_PATH/fdinfo 身份核唯一 mountinfo 记录及设备，不猜列表顺序/最大ID。真实叠层、隐藏子挂载、未知身份和数据别名均须验证。

- 包清单 504 / package-catalog / 81MB state / identity / release-center bridge / 18112 / 慢响应头：`docs/release-agent-checklist.md#包清单身份与桥接期限门禁`。包清单先核轻量认证身份，禁止为身份下载全历史；精确固定 origin、禁止重定向、正文上限和共享总期限，旧 `/state` 保持。安装核运行快照与已提交源码同源，先执行器后桥接器，不盲覆盖目录能力或重启无关服务。

- 自动增量 / automatic-incremental / 自动全量基线 / planDigest / 恢复epoch / 日志过期 / 未知提交 / 计划超时 / 异步exit2 / REPOSITORY_QUERY_ORIGINAL_OPERATION / immutable RUNNING completion / owner终态 / 历史计划扫描 / sourceRestored=false / source-restoration / docker.sock / epoch挂载别名：`docs/release-agent-checklist.md#自动增量链与恢复周期门禁`。权威成功链、异步原等待回执与独立worker终态/停止、冻结内容与最终恢复回执、来源实际日志、稳定摘要、持久互斥、原件跟踪及整个HTTP预算一起验证；仅调度闭合避免重复历史大读回，详细查询与当前链完整性保持，FAILED闭合不等于来源健康；旧目标历史严格比较保持，不追认旧点epoch。已登记保留挂载按原精确身份核验，再核实时物理重叠，不能一律拒绝合法链接或跳过挂载。

- STANDARD 配置传递 / PACKAGED_FRONTEND_PROFILE_NOT_PROPAGATED / 已登记但实际构造丢失：`docs/release-agent-checklist.md#实际封包构造配置传递门禁`。冻结基线加 transforms 必须覆盖新 owner 字段；实际封包新进程运行构造函数到首次数据库访问边界，禁止手动填充测试对象代替交付路径。

- MAIN旧clearance / mainProtectionRecoveryPin KeyError / 已消费失败历史 / selections 500：`docs/release-agent-checklist.md#旧main续办历史兼容门禁`。升级前以真实全部历史核目标选择；仅显式兼容无新保护的旧MAIN/v1且消费链最终实际成功的合同，核原配置、同点同目标及终态，不删除或改写旧记录。
- 增量恢复自增计数 / FORMAL_SCHEMA_MISMATCH / INSERT IGNORE / AUTO_INCREMENT / MinimalData / modules_from / formal_schema_evidence KeyError：`docs/release-agent-checklist.md#增量恢复冻结自增状态门禁`。ROW日志不保证重放未使用的分配号；以同一不可变expectedDataPin的完整schema恢复，先证明其它结构完全一致，仅审计修改差异计数，最终完整结构/数据校验保持。真实隔离MySQL及两个实际封包的入口加载分别先复现再验证；失败目标按正式clearance走新UI操作，不改历史或用MAX(id)+1代替。

- 父点guard重复全读 / FORMAL_CAPTURE_PIPE_DEADLINE / 父附件扫描过慢 / O_PATH inotify / 每缓冲父元数据：`docs/release-agent-checklist.md#增量父输入流检查成本与持续保护门禁`。先核原失败与源恢复、只读分测查询和保护成本；连续租约覆盖完整父文件及祖先，阶段全核、初始内容SHA与最终原字节保持。真实Linux管道/变动拒绝/FD/封包通过后才安装新提交代次；不延长超时或跳过guard。

- 增量导出工具 / MINIMAL_BINLOG_TOOL_CHANGED / FORMAL_CAPTURE_STDERR_LIMIT / mysqlbinlog tmp只读 / 空范围探测 / socket errno13 / 999:999 / 增量SQL内存容量：`docs/release-agent-checklist.md#增量导出工具实际运行门禁`。最终提交前核登记工具运行、镜像/二进制SHA、原User/安全配置、只读根/受限隔离tmpfs及源MySQL网络/PID；真实全部非空区间导出exit0/stderr0与完整范围审计分别通过。空范围或SELECT/SHOW不能替代实际处理；授权配置新代次须保留原工具和失败原件，不能忽略stderr或用额外cap替代正确运行身份。恢复前按目标实际SQL读取合同核最终展开大小、实时内存/磁盘和余量。

- 正式库恢复后增量 / FORMAL_CAPTURE_BINLOG_QUERY_SCOPE_UNPROVEN / 级联外键 / 生成列 / CHECK / 审计触发器：`docs/release-agent-checklist.md#恢复后增量日志范围门禁`。先核真实父链、UUID和完整保留范围，再在停写前只读审计全部事件；同库受控DDL不等于简单表语法。表达式仅本列/常量/明确内建函数，触发器逐FROM/JOIN核库，未知语法保持阻断；诊断遍历不作为准入成功，不跳过事件或静默改全量。

- 公司共享盘 / ORIGINAL_COMPANY_NAS_MOUNT_MISSING / 父目录没有独立挂载 / 子挂载 / mountinfo原始基线：`docs/release-agent-checklist.md#阶段1e同机可写来源的归档视图保护`。按事前实际基线比较保护目录的全部子挂载和覆盖祖先，不假定/mnt/nas独立挂载；身份/参数/增删变化仍失败，不为满足验收假设修改生产挂载。

- 原MAIN无Docker健康声明 / ACTUAL_CONTAINER_HEALTHCHECK_REQUIRED / MinIO health ready / RegisteredMainSemanticReadiness / 恢复启动存储后失败：`docs/release-agent-checklist.md#阶段1h原main语义健康与已启动存储续办`。登记MAIN三角色始终验证固定语义协议及完整身份/端口；已有Docker检查仍须通过。失败续办仅凭原实际成功启动回执与当前启动时间，在原锁和保护下精确停存储、追加证据；不能把running当healthy或覆盖旧失败。

- MAIN全局事件调度器 / FORMAL_SQL_DATABASE_CHANGED / event_scheduler=ON / SET OFF线程尚未退出 / mysql-scheduler / 旧归档和端口保护续恢复：`docs/release-agent-checklist.md#阶段1gmain事件调度器与失败保护交接`。清库前记录原状态、暂停并有界确认线程/事务归零，成功后精确恢复；失败保留暂停及原证据，按同点同目标clearance交接保护，专用演练SQL检查不放宽。

- 原MAIN资源准入 / RESTORE_RESOURCE_MYSQL_IDENTITY_INVALID / 原MySQL无演练标签 / observe_resources：`docs/release-agent-checklist.md#阶段1f原main资源观察身份`。显式MAIN核原id/image/labels/mounts/完整配置，普通空目标仍强制专用标签；不得改原容器标签或跳过实际资源门槛。

- 覆盖前保留全备 / standard冻结包与本地lightweight混淆 / payloadContentVerified=false / 独立SMB完整SHA：`docs/release-agent-checklist.md#覆盖前保留备份完整读回门禁`。先定位实际worker和封包程序pins，再核原始完整读回记录；不能从本地轻量源码或缺少布尔字段推断SAFE未读内容，不重复已证实的完整读回。

- 同机来源归档可写 / ARCHIVE_NOT_READ_ONLY / archiveMountProtection / remount,bind,ro / 单视图保护 / CIFS superblock：`docs/release-agent-checklist.md#阶段1e同机可写来源的归档视图保护`。源备份先成功，恢复持共同锁保护明确视图，失败保留，成功精确恢复；不得操作公司 /mnt/nas 或其它视图。

- Spug dataLimits / FORMAL_DATA_LIMITS_REQUIRED / maxExpandedBytes / SAFE/FAST 注入接口 / inventory content / apply_tree verify_content / RESTORE_TYPEERROR / FAILED_RETAINED / recovery-clearance / PROVEN_NO_MUTATION / ARCHIVE_LEASE_FD_BUDGET_EXCEEDED / LimitNOFILE：`docs/release-agent-checklist.md#spug-恢复包接口合同与保留失败续恢复门禁`。实际封包合同及破坏性SQL审计必验；归档句柄预算须按完整路径集实测继承；写入前和写入后失败分别按明确合同准许同点同目标，不删锁或改历史。

- 停止态补丁 JAR / Actual patched JAR differs from label / sealed-origin-program-switch / 完整检查点后零迁移续接：`docs/release-agent-checklist.md#spug-直接三服策略与普通脚本安装门禁`。真实挂载字节、原容器和数据库内容一致才复用检查点，不重备份或重放 SQL。

- Spug 后端补丁 / backend-patch / 单 JAR / super_read_only / 不修改数据库 / Quartz心跳 / 维护只读探针 / 正常运行边界v2 / 补丁挂载遮盖完整镜像：`docs/release-agent-checklist.md#后端单-jar-补丁门禁`。

- 发布完成自动删除旧包 / 旧恢复资料 / postReleaseCleanup / artifact-auto-clean / 重试目录公共锁：`docs/release-agent-checklist.md#发布验收后旧载荷回收门禁`。

- 三服表数不同 / 环境限定建表 / 治理表仅test / 同包升级后结构一致 / expectedSchemaSha256：`docs/release-agent-checklist.md#三服同版本同结构发布门禁`；修复用不可变前向迁移，不改已执行SQL，不删表凑数量；升级后核表、列、索引与约束，保留各自业务数据和迁移历史。

- 多机器发布 / 不同电脑发布 / 本机历史缺失 / 发布记录落后 / 不强制重新导出资源包 / 运行版本新于本机：`docs/release-agent-checklist.md#多机器发布接管与缺失记录分析门禁`。先只读重建可验证的当前起点，不伪造历史；缺少本机记录本身不阻塞。

- Spug构建复发 / 平台GxP配置 / 租户config/page空列表 / get-value-by-key / selected committed source / backend-artifact-contract / Boot迁移CLI / requiredGxpAuditMode / junction外部目标 / cleanup_sealed_build / 删除后未记成功 / 原包重传前清理：`docs/release-agent-checklist.md#spug-构建产物与安全清理门禁`。
- 离线镜像校验超时 / docker start wait / Java线程栈 / SIGQUIT / OOMKilled / backend-contract-diagnostics / 诊断证据写失败：`docs/release-agent-checklist.md#离线镜像校验超时证据门禁`。原探针销毁前持久记录阶段、容器状态、脱敏输出及可用线程栈；原失败、采集失败、清理失败分别保留，不能仅凭超时猜原因，活动执行器不覆盖或重启。

- Spug取消演练 / direct-three-server-v1 / 正式独立恢复 / portable UTF-8 / Nginx实际UI alias / check-executor-acceptance-ingress / 验收来源IP / firewalld精确规则：`docs/release-agent-checklist.md#spug-直接三服策略与普通脚本安装门禁`。
- full-app-release/v1 / 同包逐目标计划 / .release-state / READY gate / attemptId / RECOVERY_REQUIRED / classic overlay2 / 1GiB最低余量：`docs/release-agent-checklist.md#完整包逐目标计划与持久恢复门禁`。
- C7 / 可重建测试引擎 / RuntimeConfigPath / containerId / mysqlFlockDirectory / 官方归档身份 / 24模块：`docs/test-release-preflight.md#完整包本机回归与可重建资源门禁`。

- pytest 100% 不退出 / JUnit 0字节 / platform.node / Winmgmt / WMI / 800705af / Go heap OOM：`docs/powershell-preflight-lessons.md#python-junit-收尾与-windows-wmi`。

- AST 抽取发布函数 / stdin BOM / bootstrap 缺失 / ConvertFrom-Json 嵌套数组 / 载体错误冒充 RED / 故障注入过宽 / FAILED SQL CASE 误匹配：`docs/powershell-preflight-lessons.md#ast-测试载体与生产入口前提一致性`。

- 发布日志编码 / RELEASE_WORKFLOW_STAGE_LOG_INVALID / MalformedInputException / CP936 / LOG_DECODING：`docs/release-build-preflight-lessons.md#Windows-发布日志-UTF-8-合同`。
- 产品按钮执行器 SHA / Git 换行造成脚本指纹差异 / expected-publish-script-sha256 / 同包双摘要 / 目标 preview 漂移：`docs/release-build-preflight-lessons.md#2026-09-21-产品按钮执行器与包摘要绑定门禁`。
- 发布权限菜单固定 ID 冲突 / NOT EXISTS(id) 静默跳过 / 父菜单身份 / target-preflight：`docs/release-build-preflight-lessons.md#2026-09-21-权限菜单身份冲突与只读目标预检门禁`。
- 本地运行控制台页面自动远端读 / overview SSH / 禁写不等于禁读 / Playwright 本地审阅：`docs/release-build-preflight-lessons.md#本地主程序页面审阅前的隐式远端读门禁`。

任务启动顺序固定为：先创建或识别 `doc/tasks/<task-id>/` 并写入最小 `task.md`（目标、里程碑、预期验证、当前状态），再读本文件并只打开命中的经验文档，随后把适用门禁补入任务文档；不要全量阅读所有经验。唯一例外：PowerShell / Windows shell 任务可先执行只读 UTF-8 bootstrap 读取适用规则，bootstrap 完成后必须立即创建或更新任务文档。

- Spug 运行依赖遗漏 / SIMPLE_CONFIGURATION_INVALID / catalogueRestoreBindings / smallapp_simple / 延迟导入 / progress 载体 / preview 样式 / native exit0 业务 FAILED：`docs/release-agent-checklist.md#spug-运行资源依赖闭包门禁`。从真实入口核完整本地依赖及实际加载路径；已完成写入仅重新验收，补齐资源后核真实进程身份和页面，不修改旧失败或重复写配置。

## 经验文档写入规范（强制）

### 归档原则

- 先搜索并更新已有经验文档；不得把同类经验拆成多个重复入口。
- 可在行动前检查的问题，必须优先写入 preflight、checklist、memory 或正式流程文档；只有不能转成前置门禁的事后分析才写入 error-prevention。
- 一次性任务状态、临时数据、当前完成情况和长篇执行流水保留在 `doc/tasks/<task-id>/`，不得混入长期经验。
- 没有合适归宿且确需新建长期经验文档时，必须先取得用户明确授权。

### 门禁摘要模板

每条可执行经验必须先提供以下固定摘要，字段不得缺失：

```markdown
### <经验标题>

- Trigger: <哪些任务、关键词或现象会命中本经验>
- Preflight check: <执行风险动作前必须运行的精确检查>
- Blocker: <出现哪些结果必须立即停止>
- Verification: <证明通过的命令、字段、状态、日志或证据路径>
- Forbidden action: <禁止采用的绕过、降级、手工修补或跳过动作>
- Evidence: <来源任务、提交、releaseTag、operation id、文件或问题记录>
```

### 操作流程扩展模板

涉及构建、发布、服务器、数据库、真实 E2E、worktree、备份恢复或其他长链路操作时，在门禁摘要后按执行顺序补充：

1. `阶段 N：<阶段名称>`
2. `必查项`
3. `推荐命令`
4. `Fail Fast`
5. `必须记录`

每个问题必须记录：现象、阶段、影响、原因判断、处理动作、结果、是否可前置检查、是否可自动化、下次如何避免。

### 写入完成条件

- 在本索引增加可命中的任务关键词、错误文本、命令名、配置键或环境名路由。
- 若经验会阻塞实际流程，同步更新对应 checklist 或主流程入口。
- 在当前任务 `task.md` 摘取本次适用门禁，在 `execution-log.md` 记录验证证据。
- 使用 `rg` 验证新关键词能从索引定位到目标文档。
- 验证 UTF-8 编码和 `git diff --check`，只提交本任务产生的文件。
- 不得用模糊描述替代精确命令、字段、路径和 fail-fast 条件。

## 路由

- MAIN_SERVICE_NETWORK_CHANGED / docker stop bridge IP清空 / 动态附加网络 / frontend loopback发布端口 / IPAMConfig：`docs/release-agent-checklist.md` 的“阶段1c：MAIN动态附加网络停启”；区分固定访问端点与真实Docker分配，已清空目标保持停写并走写入后失败准许。
- MAIN/v2 / storage/v3 / 保留应用可写挂载 / Docker socket / 停止历史消费者 / Redis NONE / MinIO发布9000 / PublishedHostWriteFence / 同机来源目标：`docs/release-agent-checklist.md` 的“阶段1d：保留原 MAIN 的存储与发布端口”；真实 Linux 验证、全部 writer、共同锁和写前围栏必查。

- 反复打包 / 本地打包成功服务器失败 / 错误前移 / target-state 前移 / release-preflight / 同构安装演练 / BuildKit 缓存 / 构建缓存：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-09-07-服务器错误前移与反复打包收敛门禁`
- 一键发布 / 按钮化发布 / 发布流程程序化 / without-data / app-release / 三按钮 / ReleaseWorkflow / 环境租约 / packageDigest / manifestDigest / R31-R44 防复发：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-09-11-按钮化-app-release-工作流设计前置门禁`
- 已执行迁移不可变 / APPLIED 摘要漂移 / 改旧 SQL 头 / requiresTargetPreflight 外置 / 同名 preflight / 旧 migration 被重新 APPLY：`docs/release-build-preflight-lessons.md#2026-09-21-已执行迁移不可变与外部目标预检门禁`。
- 首次远程写入前取锁 / frontend-only Website-only 环境锁 / RELEASE_OPERATION_LOCK_LOST / 租约替换无写入 / PowerShell SSH MySQL 真实锁集成：`docs/release-build-preflight-lessons.md#2026-09-21-所有远程组件首写入前取锁与失权实链门禁`。
- build-release fresh target-state / release_build_preflight.py / prospective manifest / migration arrays drift / source dirty / release_docker_build_evidence.py / Docker COPY context fingerprint / manifest/docker-build-evidence.json / 移除 --no-cache：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-09-08-构建前-target-state-与-docker-原生缓存门禁`
- with-data DCC 对象清单 / DCC_OBJECT_SNAPSHOT_MISSING / infra_file.path MinIO 缺失 / MinIO yudao 本地对象漂移 / quay.io/minio/mc / minio/mc:latest / docker inspect unclosed action：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-09-08-with-data-安装包-dcc-对象一致性与工具镜像门禁`

- 安装包 / 不可变发布包 / build once deploy many / direct 直发 / tested attestation / package digest / manifest digest / operation mtime 相同 / requestedAt 排序 / with-data 正式服 / rollback compatibility BLOCKED / 镜像 latest：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-09-07-不可变安装包跨环境晋级审查门禁`

- PowerShell 5.1 清理 / Could not find a part of the path / MAX_PATH / 260字符 / Directory.Delete / 构建上下文删除 / targetPreflight 缺失 / requiresTargetPreflight 仅标记 / 只读查询未执行：`docs/release-build-preflight-lessons.md#2026-07-06-windows-发布-worktree-长路径门禁`，含真实PS5.1清理及目标数据门禁执行 checklist。

- 发布耗时过久 / build-release 黑箱等待 / 默认 code-only / PublishScope with-data / WITH-DATA 确认 / 40GB 全量包 / NAS robocopy / release package size summary / PreverifiedArtifacts：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-09-09-build-release-默认-code-only-与全量数据包显式门禁`
- 经验沉淀 / 新增经验 / 更新经验 / 经验文件格式 / 前置经验 / 经验门禁模板：先执行本文件“经验文档写入规范（强制）”，再按下方关键词选择目标文档。
- 测试服发布 / 仅测试服 / current HEAD test release / publish-test / 运行态验收 / release-info 版本变更说明：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\test-release-preflight.md`
- Keywords: 发布后登录页租户选择器, 测试租户未选中, 默认芋道源码, Element Plus el-select 登录租户, tenantFieldFilled, 发票凭证打印助手 E2E -> `D:\ProjectPackage\Int\IntRuoyiMaintance\docs\test-release-preflight.md#2026-08-30-发布后登录页租户选择器门禁`
- Keywords: publish-test 远端 staging 空目录, /var/lib/docker/intruoyi-releases releaseTag empty, 本地发布包 manifest 权威, 远端 release-info 交叉验证, r260830k manifest -> `D:\ProjectPackage\Int\IntRuoyiMaintance\docs\test-release-preflight.md#2026-08-30-publish-test-远端-staging-清理与-manifest-权威门禁`
- Keywords: 发票打印助手 systemd, erp-invoice-voucher-print-assistant.service, 18733, 助手容器 tag 漂移, docker run name conflict, same-name container conflict, auto-restart, KINGDEE_ENV_PATH, KINGDEE_RUNTIME_DIR -> `D:\ProjectPackage\Int\IntRuoyiMaintance\docs\test-release-preflight.md#2026-09-03-发票打印助手-systemd-与容器-tag-漂移门禁`
- 反馈修复测试服发布 / 本机可以测试服不行 / release-info gitChanges / 版本变更说明未生成 / 李萍.xlsx / WORK_ORDER_NOT_FOUND / ACTIVE_TASK_NOT_FOUND / WORKSTATION_NOT_FOUND：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\test-release-preflight.md#2026-08-02-反馈修复测试服发布与业务数据分层门禁`
- publish-test preview 崩溃 / release package candidate scan / dead RUNNING operation / runtime-control JVM 退出：`docs/release-build-preflight-lessons.md#2026-07-11-runtime-control-发布候选扫描与-dead-operation-门禁`。
- PowerShell host:port 插值 / SSH IO pending / bash `$()` / Playwright 浏览器缓存 / release-info mojibake：`docs/powershell-preflight-lessons.md`，标题“2026-07-11 PowerShell/SSH/Playwright 发布验收门禁”。
- 仅测试服运行态验收 / release-info / 运行控制台版本变更说明 / Playwright 版本对话框：`docs/test-release-preflight.md#2026-07-11-仅测试服发布运行态验收新增门禁`。
- 维护控制台临时 worktree 构建 / pnpm approve-builds / ERR_PNPM_IGNORED_BUILDS：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md`
- pnpm approve-builds 空结果但 install 仍因 ERR_PNPM_IGNORED_BUILDS 失败：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md`
- pnpm 10.25 onlyBuiltDependencies / pnpm ignored-builds / esbuild vue-demi rebuild / 临时 package.json restore：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md`

- PowerShell 命令编排 / 中文编码 / 终端输出预检：先读权威共同规则 `docs\powershell-memory.md`，维护仓专项增量再读 `D:\ProjectPackage\Int\IntRuoyiMaintance\docs\powershell-preflight-lessons.md`
- 构建发布耗时 / 真实 E2E 发布预检：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md`
- 已提交 git 版本发布 / clean worktree 发布输入 / 发布前置门禁：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md`
- GitHub 推送 / git push / GH001 / Large files detected / pre-receive hook declined / 历史大文件 / Git LFS / 100 MB：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-07-24-github-推送前历史大文件门禁`
- Windows 发布 worktree 长路径 / Filename too long / 维护仓历史 evidence 检出失败：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md`
- build-release 目标主机参数 / TestServerHost / BackupServerHost / ProdServerHost / runtime env 生成：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md`
- publish-int-ruoyi NasConfigPath / NAS JSON / runtime-control.local.yaml 误传 / ConvertFrom-Json maintenance：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md`
- publish-int-ruoyi sourceRepos ordered dictionary / Get-ReleaseObjectPropertyText / codex.ps1 / empty Git change facts / frontend release-info gitChanges / detached HEAD pre-commit / No branch runtime profile：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-08-02-发布脚本-manifestchangeset-生成门禁`
- 展厅图片 smoke gate / 远端 MySQL stdout 中文路径 / `infra_file.path` / `HEX(path)` / `EscapeDataString` / `showrooms[].products`：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-07-20-展厅图片-smoke-gate-中文路径解码门禁`
- 不带数据发布 / without-data / code-only / app-release / SkipDatabaseSync / SkipMinioSync / manifest 无数据目录验证 / Object Lock 探针 / eDHR protected storage verifier / MinIO 数据同步：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-09-14-app-release-无数据部署不得写-edhr-object-lock-探针`
- FORBIDDEN_HARDCODED_TARGET_IP / FORBIDDEN_SECRET_PATTERN / target-data-preflight.json / ops-runtime config / backup-ops.config.json / backup-ops.secrets.example.json / manage-int-ruoyi-remote-root-disk.ps1 / 包内目标环境证据：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-09-14-app-release-包内禁止目标环境证据与-ops-配置`
- required SQL 空候选 / no-op / 清洗工序参数 / mes_pro_process_pool_device_parameter_rule / No active cleaning process ultrasonic cleaner parameter rules found / candidate_rule_count / target preflight 精确阻断：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-09-14-required-sql-空候选数据必须-no-op-或-target-preflight-精确阻断`
- ReleaseWorkflow 授权消费后派发失败 / PROMOTING_PROD_EXECUTION_COMMITTED / RELEASE_WORKFLOW_STAGE / BUILDING marker missing / 生成程序安装包复用旧包 / environment lease / productionWriteEnabled：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-09-16-releaseworkflow-授权后未知态与阶段事件门禁`
- release-migration dependsOn 缺失 / SQL 元数据依赖不存在 / rollback-migration 混入发布扫描根 / migration policy gate：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md`
- DCC 分类 lifecycle_stage / NOT NULL 迁移 / required SQL 空值 / deleted=1 历史归档行：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md`
- 测试服远端 MySQL 查询 / ruoyi-vue-pro 业务库 / 容器内 MYSQL_ROOT_PASSWORD / SSH 多层引号：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md`
- runtime-control.local.yaml / repo-root / frontend-root / 临时发布 worktree / 控制台健康检查：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md`
- 发布 / 备份 / 恢复 / 服务器容量：`docs\release-backup-restore.md`
- 备份脚本唯一源码 / backup-ops source of truth / 维护仓副本漂移 / 计划任务 principal S4U ACL / RepositoryEnvironment / backup-ops.ps1 RepositoryEnvironment / productionBackupConfirmText secrets / completedAt 新鲜度：`docs\release-backup-restore.md#正式服备份计划任务状态门禁`
- 正式服 backup-now + 备份服 rehearsal / production source -> backup repository / same backupId / TargetEnvironment prod backup mismatch / backup-source NAS 未就绪 / INTBK-2003 / MySQL 恢复 dump 不在受保护 BackupPackage / INTBK-3002 / source temp dump / MinIO 对象备份 / INTBK-4001 / Invalid JSON primitive: Unable / Docker pull status lines / mc --json / DCC manifest / INTBK-6001 / dcc_object_inventory_missing / 对象 inventory 覆盖率 / checksums / Get-FileHash 缺失 / INTBK-6003 / rehearsalStatus verified PASSED 冲突 / backendHealth frontendHttp200 loginReachable fileDownloadSample / rehearsal bucket runtime 隔离：`docs\release-backup-restore.md#正式源备份到备份服隔离演练仓库门禁`
- ChatGPT 网页备份恢复 / 按钮化备份恢复 / 立即备份按钮 / 选择备份包恢复 / backup-now BackupKind / restore-data 恢复候选 / restore-candidates / selectedBackupId 服务端候选解析 / 演练候选 / 受控恢复候选 / candidateType / NOT_RUN / PASSED / chainDigest / manifestDigest / 候选过期 / UNKNOWN / 版本化恢复目录 / `.bat` 入口漂移 / 静态现状 vs 实时恢复就绪：`docs\release-backup-restore.md#按钮化备份恢复入口门禁`
- 几百 GB 备份恢复里程碑 / 第一版真实增量 / 全量增量链恢复 / M1-M6 / 大数据量备份顺序 / 增量不能后置 / 整链恢复不能后置 / 独立恢复控制平面 / 独立故障域备份 / 源账号不能删除 / binlog purge / 最大链年龄 / 支持矩阵：`docs\release-backup-restore.md#大数据量备份恢复首版里程碑顺序门禁`
- 服务器访问 / 重启 / 远端联调：`docs\server-access.md`
- 前端页面 / 表格 / 样式：`D:\ProjectPackage\Int\IntPP\FRONTEND_STYLE.md`
- 项目错误预防短记忆：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\agent-memory\project-error-prevention.md`

## 任务门禁

- 在 `task.md` 只摘命中文档的门禁，写入 `## 经验门禁`。
- 涉及服务器写入、发布、恢复、大文件上传、真实 E2E、worktree 合并或清理等高风险动作前，`execution-log.md` 必须先记录 `GREEN: experience-preflight -> PASS` 或 `BLOCKER: experience-preflight -> <原因>`。
- 没有 `experience-preflight` 记录时，不执行长链路或高风险动作。

- 发布 mark-tested / mark-release-tested / selectedRecoverySetCandidateId / recovery set 候选：见 `docs/release-agent-checklist.md`，标题“4. mark-tested 放行规则”；自由文本参数引号问题见 `docs/release-build-preflight-lessons.md#2026-07-06-mark-tested-本地启动参数引号门禁`。
- 发布验证 / 正式服端口 / docker compose ps / 48081 / 8081：见 `docs/release-build-preflight-lessons.md#2026-07-04-正式服验证必须读取-docker-compose-端口映射`。
- 发布构建后 sourceRepos 校验：完整契约入口是发布包根目录 `manifest.json`，不是兼容概要 `release-manifest.json`；详见 `docs/release-build-preflight-lessons.md#2026-07-05-发布-manifest-sourcerepos-校验入口`。
- 发布部署动作参数契约：`publish-test/promote-prod/promote-backup` 不传 `publishScope`，必须传 `targetEnvironment` 与 `releaseTag`；详见 `docs/release-build-preflight-lessons.md#2026-07-05-deploy-action-preview-参数契约`。
- 已测试包发布正式服按钮 / production preview / release workflow / 不可变包 / generic promote-prod / 手填 releaseTag / RECOVERY_REQUIRED：见 `docs/release-agent-checklist.md` 标题“5.0 “已测试包发布正式服”按钮入口门禁”及 `doc/tasks/20260918-prod-promotion-button-design/`。
- Keywords: publish-test preview msg=publishScope, deploy action publishScope, includeOnlyOffice includeShowroomBuildPackage, r260719i preview 400 -> `docs/release-build-preflight-lessons.md#2026-07-05-deploy-action-preview-参数契约`
- required SQL 菜单硬编码 ID / system_menu 占用 / 900301 / 900302 / 权限漂移：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md`
- 发布脚本自由文本参数 / Start-Process ArgumentList / mark-tested TestConclusion 引号门禁：见 `docs/release-build-preflight-lessons.md` 的 “2026-07-06 mark-tested 本地启动参数引号门禁”。
- `docs/release-build-preflight-lessons.md`：测试服 HEAD 发布前置经验，覆盖 clean worktree、pnpm 版本、SQL metadata、Smart Release 输入、大镜像分块上传、runtime-control API、UTF-8/SSH 输出校验和发布后 fail-fast 条件。（2026-07-09 任务 `20260709-head-test-server-release` 更新）

- build-release API 预览 targetEnvironment 参数契约：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-07-09-build-release-预览请求不得携带-targetenvironment`

- build-release 三环境预览 ProdServerHost 门禁：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-07-09-build-release-三环境预览必须含-prodserverhost`
- 2026-07-09：build-release 前必须执行实际维护仓 ops 迁移元数据策略门禁，`type` 只允许 schema/data/menu/config/permission/seed 作为可执行迁移，修复 SQL 元数据需同步补 `script/tests` 覆盖；`20260714_dcc_personal_file_decommission.sql` / `Release migration metadata missing` / `executable migration cannot depend on evidence-only migration` / `20260814_mes_c015_route_dcc_qa_reconciliation_schema` / `20260814_mes_c015_route_dcc_qa_reconciliation_backfill` / app gate PASS 但 ops gate FAIL 也命中该门禁；详见 `docs/release-build-preflight-lessons.md#2026-07-09-build-release-迁移元数据必须先过全量策略门禁`。
- 2026-07-29：`20260726_system_codex_smart_scheduling_test_items.sql` / `tmp_codex_smart_scheduling_checkpoint_seed` / `Can't reopen table: 'seed'` 命中 MySQL 1137 门禁；发布前静态测试必须扫描同一语句或嵌套子查询重复读取临时 seed 表；详见 `docs/release-build-preflight-lessons.md#2026-07-09-publish-test-sql-不得复用同一派生临时表别名触发-mysql-1137`。
- 2026-07-31：`expected_checkpoint_count` / `actual_checkpoint_count` / `SELECT COUNT(*) INTO` / `fa6137aa` / `release-20260731-smartseed-tempfix-head-test-r260731d-r1` 命中 MySQL 1137 门禁；详见 `docs/release-build-preflight-lessons.md#2026-07-09-publish-test-sql-不得复用同一派生临时表别名触发-mysql-1137`。
- 2026-07-09：publish-test required SQL 若出现 MySQL 1137 Can't reopen table，先冻结远端 operation/migration/env 证据，再拆分或落表修复 SQL 并补 script/tests，最后重新构建新的 releaseTag；详见 `docs/release-build-preflight-lessons.md`，标题“2026-07-09 publish-test SQL 不得复用同一派生/临时表别名触发 MySQL 1137”。
- 2026-07-09：publish-test required SQL 不得依赖测试服手工业务数据；出现 Missing <业务对象> 时先冻结 operation/migration/业务表快照，再通过迁移自给或 dependsOn 修复并重新构建新 releaseTag；详见 docs/release-build-preflight-lessons.md#2026-07-09-publish-test-required-sql-前置业务数据必须由迁移自给或显式依赖。


- Keywords: code-only required SQL, type=data, publishScope=code-only, SkipDatabaseSync, SkipMinioSync, preflight-plan APPLY data migration
  - Read: `docs/release-build-preflight-lessons.md`
  - Gate: code-only 发布前确认 data required SQL 不进入远端 MySQL 执行队列；如会执行，阻塞并修复发布脚本后重建 releaseTag。


- Keywords: IntRuoyi code-only component, Component intruoyi, Website dirty sourceRepos, website package directory, manifest sourceRepos dirty
  - Read: `docs/release-build-preflight-lessons.md`
  - Gate: IntRuoyi 后端/前端发布 build-release 必须显式 `-Component intruoyi`；manifest 不得包含 Website 仓或 website 包目录。


- Keywords: preflight-plan missing type, manifest requiredSql type map, code-only data SQL skip, requiredSqlTypeByMigrationId, RT000006 data migration
  - Read: `docs/release-build-preflight-lessons.md`
  - Gate: code-only required SQL 过滤必须从 manifest requiredSql 回查 migration type；preflight item 缺 type 不得导致 data SQL 执行。


- Keywords: Java native memory allocation failed, Maven build memory, hs_err_pid, build-release memory, insufficient memory JVM
  - Read: `docs/release-build-preflight-lessons.md`
  - Gate: build-release 前检查内存余量；JVM native memory 失败必须冻结 hs_err 与内存快照，降低构建内存压力后重建新 releaseTag。
- Keywords: prod-preflight-release, ProdDryRunEvidencePath, sanitized package workspace, Copy-Item, robocopy, shutil.copytree -> `docs/release-build-preflight-lessons.md`
- Keywords: worktree remove failed, residual worktree directory, Invalid argument, Directory not empty, r260709ce cleanup -> `E:/IntRuoyi/docs/worktree-memory.md`
- Keywords: frozen release baseline, build start worktree commit, source HEAD drift after build, 不追逐后续提交 -> `docs/release-build-preflight-lessons.md`
- Keywords: mes_pro_route_schedule_config conflict, route schedule config duplicate, 工序维度收敛, conflict guard -> `docs/release-build-preflight-lessons.md`
- Keywords: Manifest v1 legacy release-manifest frontend commit, schema-specific manifest validation -> `docs/release-build-preflight-lessons.md`
- Keywords: Manifest artifact sha256 prefix, sha256:<64hex>, 281 hash mismatch, hash prefix normalization -> `docs/release-build-preflight-lessons.md#2026-07-10-manifest-artifact-sha256-前缀门禁`
- Keywords: Get-FileHash uppercase, sha256 lowercase, artifact hash false mismatch, r260731c hash assertion -> `docs/release-build-preflight-lessons.md#2026-07-10-manifest-artifact-sha256-前缀门禁`
- Keywords: runtime-control Linux powershell.exe, 运维矩阵 ERROR unknown, release-status current tag null, release-info 版本变更说明 -> `docs/release-build-preflight-lessons.md`
- Keywords: PowerShell pipe Python Node 中文问号, subprocess text CRLF ssh bash, $LASTEXITCODE stderr, $Args automatic variable -> `docs/powershell-preflight-lessons.md`
- Keywords: Python subprocess Get-FileHash CommandNotFoundException, PSModulePath, PSHOME, PowerShell 5.1混入7模块, Utility显式导入 -> `docs/powershell-preflight-lessons.md#Python子进程与混合PowerShell模块搜索路径`
- Keywords: PowerShell heredoc, Missing file specification after redirection operator, Bash heredoc <<, python -c newline, U+FEFF BOM stdin, Playwright 中文正则, rg -- lookahead, preview 参数 flag 错位, -RequireTested, 脱敏误伤 ruoyi-vue-pro, -ProdServerHost -> `docs/powershell-preflight-lessons.md`，标题“2026-07-13 PowerShell 发布脚本承载、参数解析与证据脱敏门禁”
- Keywords: ssh -n bash -s, Windows text mode CRLF, binary stdin, remote MySQL heredoc, release lock empty query, migration failed count -> `docs/powershell-preflight-lessons.md#2026-07-13-ssh-stdinwindows-二进制-lf-与远端-sql-验收门禁`
- Keywords: post_failure_probe.py, set pipefail CRLF, Windows text mode stdin, release post-failure probe r260806b, UTF-8 bytes LF stdin -> `docs/powershell-preflight-lessons.md#2026-07-10-windows-subprocess-向-ssh-bash-标准输入必须禁用-crlf-转换`
- Keywords: concurrent publish, releaseTag drift, operation lock RUNNING, 并发发布, 目标版本漂移, .env compose image release-info 不一致 -> `docs/test-release-preflight.md#并发发布与目标版本漂移门禁`
- Keywords: publish-test preview BackupServerHost metadata, forbidden host token, ServerHost target gate, 172.30.30.59 误判 -> `docs/test-release-preflight.md`，标题“2026-07-12 publish-test 目标字段与版本说明验收门禁”
- Keywords: SmartReleaseBaselineManifestPath missing, enableSmartReleaseReport failed, smart release report-only baseline -> `docs/release-build-preflight-lessons.md#2026-07-12-smart-release-报告基线门禁`
- Keywords: Manifest v1 changeSet.component, legacy release-manifest component, schema-specific manifest validation -> `docs/release-build-preflight-lessons.md#2026-07-12-manifest-v1-与-legacy-schema-分离校验`
- Keywords: PowerShell $PID automatic variable, cleanup process self-match, r260712p worktree removal, command line guard -> `docs/powershell-preflight-lessons.md#2026-07-12-powershell-自动变量与进程守卫门禁`
- Keywords: migration policy gate --json unsupported, run-release-migration-policy-gate --output, frozen script parameter contract -> `docs/release-build-preflight-lessons.md#2026-07-12-冻结-worktree-脚本参数契约门禁`
- Keywords: build-release missing ProdServerHost, three environment host preview, TestServerHost ProdServerHost BackupServerHost -> `docs/release-build-preflight-lessons.md#2026-07-13-build-release-三环境-host-完整性门禁`
- Keywords: release worktree frontend node_modules missing, cross-env not recognized, yudao-ui-admin-vue3 frozen install -> `docs/release-build-preflight-lessons.md#2026-07-13-release-worktree-双前端依赖恢复门禁`
- Keywords: timed test release, 分段耗时统计, clean app worktree frontend dependency, cross-env.cmd missing before build-release, prepare-frontend-dependencies before build-release, r260829k -> `docs/release-build-preflight-lessons.md#2026-08-29-带计时真实发布的-app-前端依赖预热与耗时归因门禁`
- Keywords: release log secret, mysql -p plaintext, 发布日志明文密码, request-command-log 脱敏, raw secret log -> `docs/release-build-preflight-lessons.md#2026-07-10-发布日志凭据脱敏门禁`
- Keywords: Spring context smoke, No default constructor found, BeanCreationException, UnsatisfiedDependencyException, MesTeamLeaderProcessConfigServiceImpl, multiple constructors, @Autowired constructor -> `docs/release-build-preflight-lessons.md#2026-08-06-后端-spring-context-smoke-与多构造函数-bean-门禁`
- Keywords: mes_pro_route_use_process_batch_record missing, mes_pro_route_use_process_batch_record_legacy_20260709, ERROR 1146, 20260708_mes_batch_record_version_phase_one, route flow legacy rename order -> `docs/release-build-preflight-lessons.md#2026-07-13-required-sql-兼容路线流迁移重命名顺序`
- Keywords: docker inspect crash, Exception 0xc0000005, local container env, raw docker env secrets, LocalMySqlContainer, LocalMinioContainer -> `docs/release-build-preflight-lessons.md#2026-07-13-build-release-本地-docker-inspect-与-env-脱敏门禁`
- Keywords: docker build no new log, Docker Desktop Linux engine 500, buildx _ping timeout, build-release BuildKit hang, Docker preflight passed then build hung, docker-buildx CPU, manifest absent after docker kill -> `docs/release-build-preflight-lessons.md#2026-07-19-build-release-docker-buildkit-卡顿诊断门禁`
- Keywords: infra_release_operation_lock updated_time, update_time, Unknown column updated_time, release lock schema -> `docs/release-build-preflight-lessons.md#2026-07-13-远端发布锁表查询必须先按真实-schema-校验`
- Keywords: mark-release-tested targetEnvironment, mark-tested targetEnvironment, selectedRecoverySetCandidateId restore candidate -> `docs/release-build-preflight-lessons.md#2026-07-13-mark-tested-payload-不得携带-targetenvironment`
- Keywords: runtime-control state-dir release worktree dirty, ?? runtime, operation state logs cache dirty sourceRepos -> `docs/release-build-preflight-lessons.md#2026-07-13-运行控制台-state-dir-不得污染-release-worktree`
- Keywords: runtime-control.local.yaml secret, release-status timeout, release-packages timeout, direct manifest lookup, publish-test log secret -> `docs/release-build-preflight-lessons.md#2026-07-13-测试服发布验收配置脱敏与-direct-manifest-lookup-门禁`
- Keywords: clean maintenance worktree local config absent, runtime-control.local.yaml missing, generated runtime dirty, maintenance worktree runtime folder -> `docs/release-build-preflight-lessons.md#2026-07-13-clean-maintenance-worktree-local-config-与-runtime-输出门禁`
- Keywords: UNC NAS manifest false negative, package lookup preview, historical failed migration, target release migration failure count -> `docs/release-build-preflight-lessons.md#2026-07-13-发布包可用性与历史-migration-失败分层门禁`
- Keywords: preview arguments RequireTested switch flag parser, SkipDatabaseSync SkipMinioSync flag, ServerHost preview gate false negative -> `docs/release-build-preflight-lessons.md#2026-07-13-preview-参数解析必须兼容-switch-flag`
- Keywords: AGENTS rule conflict, 规则优先级, previous task ownership, concurrent worktree ownership, 仅测试服完成定义 -> 先读全局 `C:\Users\BJB110\.codex\AGENTS.md` 的 `Rule Precedence and Task Ownership`，再读当前目录最近的项目 `AGENTS.md`
- Keywords: Invoke-WebRequest Content byte array, Invoke-RestMethod health status, process scan exclude current PID -> `docs/powershell-preflight-lessons.md`
- Keywords: task-closeout status unknown, Current Status completed, cleanup preview apply, worktree Directory not empty -> `docs/release-build-preflight-lessons.md` and `docs\worktree-memory.md`
- Keywords: task-closeout runtime log lock, PermissionError WinError 32, runtime-control-main err log, long-running process log under task dir -> `docs/release-build-preflight-lessons.md#2026-07-13-task-closeout-长运行进程日志目录门禁`
- Keywords: Playwright CLI daemon residual, .playwright-cli page snapshot, output/playwright task directory lock, r260731c-r2 cliDaemon, stop task-owned daemon only -> `docs/release-build-preflight-lessons.md#2026-07-13-task-closeout-长运行进程日志目录门禁`
- Keywords: release-info CRLF, releaseInfoTagOk false, console-error-string-parser, Errors: 0, Warnings: 0, residual-release-worktree-root, r260713j physical root -> `docs/release-build-preflight-lessons.md#2026-07-13-release-info-与运行控制台验收解析门禁` and `docs/release-build-preflight-lessons.md#2026-07-13-release-worktree-物理根目录复核门禁`
- Keywords: ready_for_closeout, verification-report keep, cleanup apply, closeout state machine, completed after cleanup -> `docs/release-build-preflight-lessons.md#2026-07-10-发布任务-closeout-状态与清理契约` and `docs\worktree-memory.md`
- Keywords: system_menu.id must be an integer literal, duplicate system_menu.id detected across release SQL history, INSERT INTO system_menu SELECT ON DUPLICATE KEY UPDATE VALUES, release SQL parser false positive, 20260714_signature_my_signature_admin_menu -> `docs/release-build-preflight-lessons.md#2026-07-16-release-preflight-菜单-sql-解析边界门禁`
- Keywords: target checksum differs from manifest, required SQL checksum drift, 20260513_dcc_base_schema, Duplicate entry 6813, system_menu.PRIMARY, INSERT INTO system_menu SELECT WHERE NOT EXISTS permission -> `docs/release-build-preflight-lessons.md#2026-08-03-required-sql-checksum-漂移重放菜单主键门禁`
- Keywords: r260803b, release-20260803-dcc-menu-replay-fix-test, required SQL 修复后仅测试服成功, CONTROLLED_PRINT_PERMISSION_COUNT, SYSTEM_MENU_6813_COUNT -> `docs/test-release-preflight.md#2026-08-03-required-sql-修复后仅测试服-r260803b-成功闭环门禁`
- Keywords: r260803b closeout, index.lock, background git status, hunk-level staging, 48181 restore main path, pnpm symlink residual, Node fs.rmSync cleanup -> `docs/release-build-preflight-lessons.md#2026-08-03-发布成功后主线合回必须检查并发索引门禁` and `docs/release-build-preflight-lessons.md#2026-08-01-release-worktree-ignored-依赖残留清理门禁`
- Keywords: 发布成功后合回主线, mainline merge staged dirty, 并发暂存, 同一 SQL 文件非本任务 hunk, fix worktree cleanup blocked -> `docs/release-build-preflight-lessons.md#2026-08-03-发布成功后主线合回必须检查并发索引门禁`
- Keywords: vue/no-unused-vars, vite-plugin-eslint, pnpm build:test, ProcessWipTable, sortColumnAttrs, handleTemplateSortChange, slot unused vars -> `docs/release-build-preflight-lessons.md#2026-07-16-release-build-前端-eslint-slot-未使用变量门禁`
- Keywords: 20260718_system_entitlement_management, system_entitlement_policy, system entitlement migration metadata, missing release-migration metadata, system entitlement policy SQL -> `docs/release-build-preflight-lessons.md#2026-07-19-system-entitlement-迁移元数据门禁`
- Keywords: unknown release-migration metadata key, dependsOn missing migration, invalid type, schema,menu, backfill, migration type 集合不一致, Python gate, PowerShell parser, publish-int-ruoyi type enum, 20260812_mes_pqc_dcc_qa_c00_backfill, .sql dependsOn suffix, 20260715_mes_schedule_capacity_mode_unification, 20260717_mes_route_process_workstation_binding, 20260717_mes_edhr_filler_minimal_permissions, 20260717_bpm_form_center, 20260718_mes_feedback_import_record_direct_progress -> `docs/release-build-preflight-lessons.md#2026-07-19-release-migration-结构化字段类型集合与-dependson-后缀门禁`
- Keywords: setReleaseActionLocked, getWorkTaskId, setBatchRecordVersionNo, withdrawVoidBatchExecution, updateApprovalFieldsToDraft, MesProBatchRecordParsedCell, isReviewedCellRule, getCellRuleSource, @Override 签名漂移, MES companion contract, yudao-module-mes compilation failure -> `docs/release-build-preflight-lessons.md#2026-07-19-build-release-mes-companion-contract-编译门禁`
- Keywords: withdrawVoidBatchExecution frontend export, edhr change API missing export, RollupError not exported, BatchExecutionListPage import change.ts -> `docs/release-build-preflight-lessons.md#2026-07-19-frontend-edhr-companion-api-export-门禁`
- Keywords: frontend build:test timeout, vite-plugin-progress EEXIST, node_modules .progress, .progress.json, dist cleanup, dist-test cleanup, residual node vite esbuild pnpm process -> `docs/release-build-preflight-lessons.md#2026-07-23-frontend-buildtest-vite-progress-cache-门禁`
- Keywords: ERROR 1267, Illegal mix of collations, utf8mb4_unicode_ci, utf8mb4_general_ci, 20260717_mes_edhr_filler_minimal_permissions, tmp_edhr_filler_required_permission, system_entitlement_policy no-op -> `docs/release-build-preflight-lessons.md#2026-07-19-publish-test-required-sql-collation-门禁`
- Keywords: 20260726_dcc_codex_test_items_seed, system_codex_test_case, system_codex_test_checkpoint, utf8mb4_0900_ai_ci, utf8mb4_unicode_ci, Codex test seed ERROR 1267 -> `docs/release-build-preflight-lessons.md#2026-07-29-system_codex_test-seed-collation-门禁`
- Keywords: 20260726_system_codex_smart_scheduling_test_items, ensure_system_codex_smart_scheduling_test_items, tmp_codex_smart_scheduling, utf8mb4_general_ci, utf8mb4_0900_ai_ci, release-20260801-intmain-head-test-r260801a-r2, Codex smart scheduling seed ERROR 1267 -> `docs/release-build-preflight-lessons.md#2026-07-29-system_codex_test-seed-collation-门禁`
- Keywords: ERROR 1644, Role id 910311 is already occupied, system_role.id, bpm_admin, 20260718_bpm_admin_role_assignment, electronic_signature_admin, LAST_INSERT_ID -> `docs/release-build-preflight-lessons.md#2026-07-19-publish-test-角色-id-硬编码占用门禁`
- Keywords: Missing enabled full-scope admin menu, tmp_audit_admin_expected_permission, tmp_audit_admin_expected_menu, 990226, dcc:project-code-assignment:audit:query, required SQL 权限菜单兼容 -> `docs/release-build-preflight-lessons.md#2026-07-22-publish-test-required-sql-权限菜单兼容门禁`
- Keywords: dcc master points to obsolete revision, OBSOLETE_CHAIN, 20260718_controlled_content_lifecycle, dcc_controlled_file_master, current_active_controlled_file_id, file_number, controlled content lifecycle -> `docs/release-build-preflight-lessons.md#2026-07-19-controlled-content-生命周期迁移-obsolete_chain-门禁`
- Keywords: controlled_content_version_ref.content_key, CAST master id AS CHAR collation, utf8mb4_0900_ai_ci, utf8mb4_unicode_ci, controlled content content_key ERROR 1267 -> `docs/release-build-preflight-lessons.md#2026-07-19-controlled-content-content_key-cast-collation-门禁`
- Keywords: ERROR 1406, Data too long for column menu_ids, system_tenant_package.menu_ids, 20260717_bpm_form_center, backup promote menu_ids length -> `docs/release-build-preflight-lessons.md#2026-07-19-backup-promote-tenant-package-menu_ids-长度门禁`
- Keywords: r260719k release failure prevention checklist, 三环境 code-only 发布复发防止, MES companion, frontend export, BuildKit, required SQL collation, menu_ids -> `docs/release-agent-checklist.md`，标题“2026-07-19 r260719k 发布失败复发防止清单”
- Keywords: test-only release, r260806c only test release success, release-20260806-intmain-head-test-r260806c-r1, publish-test, test server runtime verification, release-info dialog, frozen release worktree, only test server -> `docs/test-release-preflight.md`
- Keywords: r260808a only test release success, release-20260808-intmain-head-test-r260808a-r1, runtime console 48182, release-status loading, 查看变更 wait releaseTag, publish-test summary queued but log progresses, migration status per-row long running -> `docs/test-release-preflight.md#2026-08-08-运行控制台-release-status-等待与端口隔离验收门禁`
- Keywords: clean release worktree runtime-control.local.yaml missing, repo-root frontend-root ops-root state-dir release worktree config, build ps1 untracked runtime cleanup, r260808a config gate -> `docs/release-build-preflight-lessons.md#2026-08-08-clean-release-worktree-本机-runtime-control-配置门禁`
- Keywords: PowerShell Stop-Process Start-Process Remove-Item blocked, process policy rejected, foreground runtime-control 48182, bounded runtime directory cleanup, r260808a -> `docs/powershell-preflight-lessons.md#2026-08-08-powershell-进程删除策略拦截与端口隔离门禁`
- Keywords: publish-test failed env drift, .env IMAGE_TAG advanced but containers old image, release lock FAILED, migration failed count, actual image tag mismatch -> `docs/test-release-preflight.md#publish-test-失败后-env-与实际镜像漂移门禁`
- Keywords: publish-test backend health timeout, image tag switched but backend failed, curl exit 56, Application run failed, backend startup restart, release-20260806-intmain-head-test-r260806b-r2 -> `docs/test-release-preflight.md#publish-test-失败后镜像已切换但后端启动失败门禁`
- Keywords: r260803a env drift, release-20260803-intmain-head-test-r260803a-r1, containers still release-20260802-feedback-fix-test-r260802h-r1, migration FAILED=1 -> `docs/test-release-preflight.md#publish-test-失败后-env-与实际镜像漂移门禁`
- Keywords: r260801a env drift, release-20260801-intmain-head-test-r260801a-r2, containers still release-20260731-smartseed-tempfix-head-test-r260731d-r1, migration FAILED=1 -> `docs/test-release-preflight.md#publish-test-失败后-env-与实际镜像漂移门禁`
- Gate: 仅测试服发布任务优先读取 `docs/test-release-preflight.md`，再按失败点跳转 `release-build-preflight-lessons.md`、`powershell-preflight-lessons.md` 和 `docs\worktree-memory.md`。
- Keywords: remote python3 absent, python3 command not found, jq command not found, backup runtime verification carrier, 远端验收工具缺失 -> `docs/powershell-preflight-lessons.md#2026-07-14-远端验收工具可用性门禁`
- Keywords: worktree remove Directory not empty, r260713v release worktree residual, r260729d release worktree residual, r260731d ignored node_modules residual, git worktree registration absent physical directory exists, pnpm node_modules long path FileNotFoundError -> `docs/release-build-preflight-lessons.md#2026-07-13-release-worktree-物理根目录复核门禁`
- Keywords: only test release ssh stdin CRLF, .env IMAGE_TAG remote verification, runtime console change notes, release lock APPLIED -> `docs/test-release-preflight.md#2026-07-13-仅测试服发布远端验收脚本承载门禁`
- Keywords: runtime console dialog source commits, version change notes visible, release-info source commit verification, page-visible releaseTag -> `docs/test-release-preflight.md#2026-07-13-运行控制台版本说明与-source-commit-分层验收门禁`
- Keywords: release-20260731-smartseed-tempfix-head-test-r260731d-r1, fa6137aa, runtime console 查看变更, 发布包 组件范围 -> `docs/test-release-preflight.md#2026-07-13-运行控制台版本说明与-source-commit-分层验收门禁`
- Keywords: Python f-string literal braces, SSH verification carrier, bash SQL JSON braces SyntaxError -> `docs/powershell-preflight-lessons.md#2026-07-13-python-f-string-literal-braces-与远端验收脚本门禁`
- Keywords: SSH IO is still pending on closed socket, stdout complete, carrier warning, ruoyi-vue-pro redaction, mysql -p redaction -> `docs/powershell-preflight-lessons.md`
- Keywords: DCC file category match rule seed, dcc_file_category_match_rule, match_text match_type category_name, column-level collation, r260801d ERROR 1267, r260801e column collation -> `docs/release-build-preflight-lessons.md#2026-08-01-required-sql-seed-列级-collation-门禁`
- Keywords: release-20260801-frozen-dcc-column-collation-r260801e-r1, only test release success, build-release publish-test only, release lock APPLIED, migration failed running 0 -> `docs/test-release-preflight.md#2026-08-01-仅测试服-r260801e-成功闭环门禁`
- Keywords: PowerShell SSH docker exec mysql nested quote, Invoke-WebRequest Content byte array, process scan self match, java.exe filter, cleanup policy rejected, r260801e closeout -> `docs/powershell-preflight-lessons.md#2026-08-01-powershell-远端验收与-closeout-自匹配门禁`
- Keywords: release worktree ignored node_modules residual, Directory not empty, pnpm long path, physical worktree cleanup r260801a r260801b -> `docs/release-build-preflight-lessons.md#2026-08-01-release-worktree-ignored-依赖残留清理门禁`
- Keywords: publish-test payload includeOnlyOffice 400, build-only field in deploy action, historical FAILED migration old releaseTag, release-info package root missing, r260802a test-only -> `docs/test-release-preflight.md#2026-08-02-仅测试服-r260802a-发布-payload-与历史失败记录门禁`
- Keywords: PowerShell composite command rejected, scripts build ps1 fallback, large migration policy output, evidence summary count, r260802a -> `docs/powershell-preflight-lessons.md#2026-08-02-powershell-复合命令策略拦截与证据精简门禁`

- Keywords: 09:58后重新上传, 09:58 cutoff, 不复用旧发布证据, r260802b, HEAD-only rerun, test-only reupload -> `docs/test-release-preflight.md#2026-08-02-0958-后-r260802b-仅测试服重新上传门禁`
- Keywords: lock_key Unknown column, infra_release_operation_lock schema-first, release lock DESCRIBE, operation summary submitted queue, state-dir release worktree dirty, r260802b manifest sourceRepos -> `docs/release-build-preflight-lessons.md#2026-08-02-r260802b-release-worktree-来源-state-dir-与-schema-first-验收门禁`
- Keywords: literal \t SQL output, PowerShell Remove-Item policy blocked, Start-Process policy blocked, mjs require top-level await, createRequire playwright, release-info multiline stdout, SSH IO pending warning, r260802b carrier -> `docs/powershell-preflight-lessons.md#2026-08-02-r260802b-powershellsshplaywright-carrier-门禁`
- Keywords: release-info gitChanges, 版本变更说明未生成, r260802g no gitChanges, r260802h feedback fix test release, DirectWorkstationResolution test server stale code, 李萍.xlsx WORK_ORDER_NOT_FOUND ACTIVE_TASK_NOT_FOUND PROCESS_NOT_FOUND WORKSTATION_NOT_FOUND FEEDBACK_USER_NOT_FOUND -> `docs/test-release-preflight.md#2026-08-02-反馈修复测试服发布与业务数据分层门禁`
- Keywords: ordered sourceRepo dictionary, Get-ReleaseObjectPropertyText IDictionary, codex.ps1 ProcessStartInfo, Resolve-ReleaseChangeSummaryCodexCliCommand, empty_git_change_facts, Missing NasConfigPath, detached HEAD pre-commit Get-GitValue, No branch runtime profile -> `docs/release-build-preflight-lessons.md#2026-08-02-发布脚本-manifestchangeset-生成门禁`
- Keywords: corepack parent exited child node still running, pnpm install child process, duplicate pnpm install, ignored-builds, onlyBuiltDependencies, rebuild --pending, runtime test JSON dirty, r260809a dependency restore -> `docs/release-build-preflight-lessons.md#2026-08-10-pnpm-真实子进程完成与-ignored-builds-清零门禁`
- Keywords: r260809a only test release success, release-20260809-intmain-head-test-r260809a-r1, long publish-test RUNNING, unique operation, migration progress, runtime console 48182 static 48181 label -> `docs/test-release-preflight.md#2026-08-10-r260809a-仅测试服成功闭环与长-operation-门禁`
- Keywords: r260811a, release-20260811-intmain-head-test-r260811a-r2, release worktree frontend node_modules missing, cross-env not recognized, validate-release-manifest PackagePath, publish log mysql password redaction -> `docs/release-build-preflight-lessons.md#2026-08-11-r260811a-release-worktree-依赖manifest-与发布日志门禁`
- Keywords: r260811a only test release success, Playwright snapshot default password, runtime console 2026.06.0, release lock APPLIED, migration APPLIED SKIPPED_ALREADY_APPLIED -> `docs/test-release-preflight.md#2026-08-11-r260811a-仅测试服成功闭环与脱敏页面验收门禁`
- Keywords: PowerShell SSH MySQL BOM, MYSQL_ROOT_PASSWORD local expansion, Cannot find module playwright, chromium_headless_shell missing, .playwright-cli page snapshot secret -> `docs/powershell-preflight-lessons.md#2026-08-11-powershell-sshmysqlplaywright-cli-与-snapshot-脱敏门禁`
- Keywords: DCC_UPLOAD_SLOT_DUPLICATES_REQUIRE_MANUAL_REMEDIATION, dcc_controlled_file_temporary_file, 活跃上传槽重复, cleanup_status ACTIVE CLEANING, 测试服授权数据修复, rollback inserts, runtime console 测试服未上报, backupOps.nasUsername, Promise.all release-status -> `docs/test-release-preflight.md#2026-08-13-dcc-活跃上传槽与运行控制台配置门禁`
- Keywords: NAS release package already exists, releaseTag occupied, r260812b-r1, backup-ops release-package config blocks, log redaction regex, MYSQL_PWD redact helper -> `docs/release-build-preflight-lessons.md#2026-08-13-releasetag-占用脱敏辅助与隔离控制台完整配置门禁`
- Keywords: r260812b only test release success, release-20260813-intmain-head-test-r260812b-r2, migration total 430 applied 4 skipped 426, runtime console change notes -> `docs/test-release-preflight.md#2026-08-13-dcc-活跃上传槽与运行控制台配置门禁`
- Keywords: postcheck probe contract, Docker health none, Actuator UP, stable runtime stale jar state, main runtime-control local config obsolete repo path, maintenance JAR hash nondeterminism, ECOMPROMISED Lock compromised, task-closeout outside workspace, final runtime wrong route, worktree Directory not empty -> `docs/test-release-preflight.md#2026-08-13-发布后探针契约稳定控制台与收尾门禁`
- Keywords: code-only migration dependency closure, executable depends on skipped data, 迁移台账与 live state 漂移, form center parent menu, Missing form center parent menu, failed tag partial migrations -> `docs/test-release-preflight.md#2026-08-16-code-only-迁移依赖闭包与真实状态门禁` and `docs/release-build-preflight-lessons.md#2026-08-16-code-only-迁移依赖闭包不能只验证-id-存在`
- Keywords: `InvalidDefaultArgInFrom`, Docker ARG FROM warning, `No default constructor found`, Spring context smoke, `MesProRouteVersionSnapshotMigrationRunner`, publish-test `.env` actual image drift, raw MySQL password log, r260821h-r4 -> `docs/test-release-preflight.md#2026-08-21-r260821h-r4-失败态漂移与-spring-context-门禁` and `docs/release-build-preflight-lessons.md#2026-08-21-r260821h-r4-构建-warning-spring-context-与-失败-env-漂移`
- Keywords: publish-test failure env restore, old `.env` baseline hash, docker compose config images, actual image verification, operation log secret scan -> `docs/powershell-preflight-lessons.md#2026-08-21-发布-operation-日志脱敏与失败态远端复核门禁`
- Keywords: route snapshot BACKFILL BLOCKED blockerCount 882, temporary backend runner not exit, operation API RUNNING stale, command executor stdout timeout, env image drift, r260822a-r2 -> `docs/test-release-preflight.md#2026-08-22-r260822a-r2-route-snapshot-blocker-与-operation-终态门禁` and `docs/release-build-preflight-lessons.md#2026-08-22-route-snapshot-backfill-blocker-与异步-operation-状态收束`
- Keywords: publish operation state stale RUNNING, docker compose run --rm runner cleanup, operation final FAILED STOPPED, mysql -p raw log redaction -> `docs/powershell-preflight-lessons.md#2026-08-22-operation-长等待临时-runner-与日志脱敏复核门禁`
- Keywords: route snapshot historical data governance, BACKFILL BLOCKED 882, tenant 1 芋道源码, tenant 122 测试租户, immutable snapshot cannot infer current projection, PROCESS_ID_INVALID, PRODUCT_BOM_IDENTITY_INVALID -> `docs/test-release-preflight.md#2026-08-22-route-snapshot-历史数据治理与租户范围门禁` and `docs/release-build-preflight-lessons.md#2026-08-22-route-snapshot-backfill-blocker-的构建发布前置门禁`
- Keywords: route snapshot blocker tenant attribution, routeVersionId to tenant_id mapping, 881 source-tenant blockers, 1 test-tenant blocker, report missing tenantId -> `docs/test-release-preflight.md#2026-08-22-route-snapshot-blocker-租户精确归属门禁`
- Keywords: remote jq missing, MySQL JSONPath binary ERROR 3144, PowerShell SSH SQL quoting, HEX Chinese tenant evidence, UTF-8 SQL stdin -> `docs/powershell-preflight-lessons.md#2026-08-22-远端报告sql-诊断载体门禁`
- Keywords: nested PowerShell SSH Python quoting, local ParserError, remote read-only probe not executed, simplified SSH diagnostic command -> `docs/powershell-preflight-lessons.md#2026-08-22-嵌套-powershellsshpython-诊断命令门禁`
- Keywords: zero-byte Vue SFC, empty tracked `.vue`, `At least one <template> or <script> is required`, TrainingRulesReadonlyTab, frozen HEAD frontend source integrity -> `docs/release-build-preflight-lessons.md#2026-08-23-冻结-head-的-vue-sfc-完整性门禁`
- Keywords: rollback-migration, missing release-migration metadata, rollback SQL in sql/mysql, 20260822_mes_process_pool_active_order_completion_receipt_rollback, release package SQL root -> `docs/release-build-preflight-lessons.md#2026-08-28-rollback-migration-混入发布-sql-根目录门禁`
- Keywords: `spring_constructor_contract_gate.py`, Spring Bean 多构造器静态扫描, `constructorCount`, `autowiredCount`, `No default constructor found`, `MesProRouteVersionSnapshotMigrationRunner` -> `docs/release-build-preflight-lessons.md#2026-08-24-发布前置门禁与冻结-worktree-依赖复用实现`
- Keywords: `release_sql_contract_gate.py`, `MySQL temp table reopen risk`, `temporary table collation must be explicit`, `tmp_*`, `ERROR 1137`, `ERROR 1267`, `20260801` temp-table baseline -> `docs/release-build-preflight-lessons.md#2026-08-24-发布前置门禁与冻结-worktree-依赖复用实现`
- Keywords: `prepare-frontend-dependencies.ps1`, `.release-dependencies.json`, `FRONTEND_DEPENDENCIES_REUSED`, `pnpm ignored-builds`, `cross-env.cmd`, `vite.cmd`, `vue-tsc.cmd`, duplicate pnpm install -> `docs/release-build-preflight-lessons.md#2026-08-24-发布前置门禁与冻结-worktree-依赖复用实现`
- Keywords: operation stale RUNNING, interrupted build, preview old runtime-control config, release worktree identity, temp-table reopen, ERROR 1137, collation ERROR 1267, database release lock operation_id -> `docs/release-build-preflight-lessons.md#2026-08-24-r11-迁移临时表-operation-与构建身份门禁` and `docs/test-release-preflight.md#2026-08-24-r11-仅测试服发布终态与页面门禁`
- Keywords: required SQL archive upload, required-sql.tar, required SQL single archive, SKIP_ALREADY_APPLIED batch, Batch updating release migration state, publish-test migration state batch, mysql -p redaction, MYSQL_PWD redaction, 9c5d64f -> `docs/release-build-preflight-lessons.md#2026-08-29-publish-test-required-sql-批量化与脱敏门禁`
- Keywords: required SQL remote exact count, remote_sql_count, archiveSqlCount, REQUIRED_SQL_EXISTS, test -f remoteSqlPath, 079c6a6 -> `docs/release-build-preflight-lessons.md#2026-08-29-publish-test-required-sql-批量化与脱敏门禁`
- Keywords: required SQL APPLY single SSH, Invoke-RequiredDatabaseSqlScriptWithState, RUNNING APPLIED same ssh, FAILED catch, e4bc1e5 -> `docs/release-build-preflight-lessons.md#2026-08-29-publish-test-required-sql-批量化与脱敏门禁`
- Keywords: route snapshot hook single SSH, Invoke-RouteSnapshotIdentityMigrationCommand, route-snapshot-identity-backfill.json, route-snapshot-identity-readiness.json, READY blockerCount same ssh, f035655 -> `docs/release-build-preflight-lessons.md#2026-08-29-publish-test-required-sql-批量化与脱敏门禁`
- Keywords: ops-runtime.tar, runtime-control ops single archive, backup-ops.secrets.json preserve, Copy-ReleaseOpsRuntimePackage, f33a8ec -> `docs/release-build-preflight-lessons.md#阶段补充runtime-control-ops-包上传`
- Keywords: deploy-control.tar, Copy-DeployControlFilesToServer, compose env website runtime reset-db post-import single archive, ff1368a -> `docs/release-build-preflight-lessons.md#阶段补充deploy-控制文件上传`
- Keywords: r260829j, release-20260829-frozen-head-test-r260829j-r1, DCC registration certificate core exact CHECK expression mismatch, registrant_name nullability, MySQL CHECK_CLAUSE normalized expression, package-manifest-check, manifest output too large, cross-env.cmd vite.cmd vue-tsc.cmd clean worktree frontend dependencies -> `docs/release-build-preflight-lessons.md#2026-08-29-r260829j-clean-head-构建manifest-与-dcc-sql-合同门禁`
- Keywords: r260829j only test release success, test-release-final-gate, runtime-console-release-status, Playwright runtime console 查看变更, forbiddenProdBackupUntouched, testCurrentReleaseTag, release-info sourceRepos dirty false -> `docs/test-release-preflight.md#2026-08-29-r260829j-仅测试服成功闭环真实运行态与控制台版本门禁`
- Keywords: runtime-control operations 400, process-r260829j.json, operation state root unknown json, SSH stdin SQL batch filename too long, IO is still pending on closed socket, Playwright snapshot default password, runtime console static port label -> `docs/powershell-preflight-lessons.md#2026-08-29-r260829j-运行控制台-statessh-stdin-与-playwright-脱敏门禁`
- Keywords: r260829j worktree cleanup, git worktree remove exit 0 physical directory remains, Access to the path types is denied, Access to the path gen-mapping is denied, node_modules residual robocopy MIR cleanup -> `docs/powershell-preflight-lessons.md#阶段-4release-worktree-物理残留`
- Keywords: release worktree config/state-dir/PID, cross-repository worktree command, old console source root -> `docs\worktree-memory.md#发布-worktree-与控制台身份一致性门禁`
- Keywords: test-server expired password, tenant selector empty, authenticated page blocked, Playwright login baseline -> `docs\login-access.md#发布后页面登录基线门禁`
- Keywords: promote-prod scope dependency blocked, code-only migration closure, target preflight status blocked, prod env restore, release lock FAILED -> `docs\release-agent-checklist.md#promote-prod-目标库迁移依赖` and `docs\test-release-preflight.md#2026-08-16-code-only-迁移依赖闭包与真实状态门禁`
- Keywords: r260831c only test release success, release-20260831-cell-link-idempotency-test-r260831c-r1, final gate 28, project_code dependsOn fix, cell link migration idempotency -> `docs/test-release-preflight.md#2026-08-31-r260831c-仅测试服成功闭环与发布失败恢复门禁`
- Keywords: BLOCKED_SCOPE_DEPENDENCY before upload, target-bound preflight before env write, manifest three migration projections, live schema ledger drift, ERROR 1060 Duplicate column source_type, historical ADD COLUMN idempotency -> `docs/release-build-preflight-lessons.md#2026-08-31-code-only-target-planlive-schemaledger-漂移与-required-sql-可重放门禁`
- Keywords: publish failure env drift exact restore, payload bytes sha remote marker, no restart ledger unchanged -> `docs/release-build-preflight-lessons.md#阶段-3发布失败-env-补偿`
- Keywords: foreach in missing space, Get-History H alias, JS template PowerShell interpolation, Unexpected identifier t0, empty stdin ssh exit 0 fake green, wait cell not found -> `docs/powershell-preflight-lessons.md#2026-08-31-发布长链路跨层载荷powershell-语法与假绿门禁`
- Keywords: docker run rm cat hangs, release-info image inspection, docker create cp rm, Playwright standard directory missing module, exact Playwright 1.60.0 -> `docs/test-release-preflight.md#阶段-3浏览器与-final-gate`
- Keywords: MySQL ERROR 1059, Identifier name is too long, MySQL identifier 64, constraint index trigger procedure function event length, release_sql_contract_gate.py, operation state root unknown json, migration-policy.json, runtime-control operations 400, release preflight speedup, 真实门禁左移 -> `docs/release-build-preflight-lessons.md#2026-09-02-发布加速与真实门禁左移`
- 安装包构建前迁移演练 / schema-only / mysqldump --no-data / target-preflight / 目标只读依赖检查 / migration-rehearsal-evidence / Maven 前阻断 / 失败 releaseTag：`D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-09-10-安装包构建前必须执行结构迁移演练与目标只读预检`
- Keywords: system_users duplicate tenant canonical username, ACTIVE_DUP_GROUPS, active_canonical_username, generated column unique active user, r43 ERROR 1644, r44 电子签名用户名唯一约束, deploy-release cache .env 污染 -> `D:\ProjectPackage\Int\IntRuoyiMaintance\docs\release-build-preflight-lessons.md#2026-09-11-迁移唯一约束业务范围与发布包缓存清洁门禁`
- Keywords: Playwright 登录稳定窗口, postLoginConsoleErrorCount, postLoginFailedRequestCount, net::ERR_ABORTED, 测试租户 aoteman 发布后页面验收, r44 页面验收 -> `D:\ProjectPackage\Int\IntRuoyiMaintance\docs\test-release-preflight.md#2026-09-11-发布后-playwright-登录稳定窗口门禁`
- Keywords: 发布后自动清理, 旧容器旧镜像, 最近恢复点保护, 已核销失败现场, openingJobId, retry-release-cleanup, 镜像共享层空间 -> `docs/release-agent-checklist.md#发布验收后旧载荷回收门禁`（阶段顺序、归属与锁复核、独立重试及真实 Docker 验证）。
- MAIN_HEALTH_ENDPOINT_INVALID / frontend 127.0.0.1 / host nginx listen / 无写失败继承停写：`docs/release-agent-checklist.md#原main前端网络与继承停写门禁`。健康入口必须绑定真实原网络/监听，不猜80；写前失败若消费了停写clearance，精确继承原observation和scheduler custody，不启动writer凑准入。
- target-installation.json / previousReceiptPin / 活动回执轮转 / 原历史清单 / 安装代次保全：`docs/release-agent-checklist.md#授权控制升级的活动回执历史保全`。原清单不改；唯一授权活动回执须逐字节证明原归档到当前完整链，其余原路径逐SHA保持，业务操作后重新验证。

- Keywords: 发布后自动清理, 旧容器旧镜像, 最近恢复点保护, 已核销失败现场, openingJobId, retry-release-cleanup, 镜像共享层空间, Mounts顺序指纹, blockedReleaseTags, 旧恢复日志摘要不一致整组保留, 旧目录缺manifest整组保留 -> `docs/release-agent-checklist.md#发布验收后旧载荷回收门禁`（阶段顺序、归属与锁复核、独立重试及真实 Docker 验证）。

- 冻结路线快照 / 跨租户导入错键 / 74个排程索引 / APPLIED后晚导入 / 停止态前向发布 / check-target-origin / Registered baseline mismatch / 停服来源GxP配置 / read-stopped-gxp：`ops/spug/release-center/ROUTE_IMPORT_CORRECTION.md`；已执行迁移仍须在停服前PRECHECK现有快照，不能重放BACKFILL。专项纠正固定原SHA/引用、封存原文及事务审计；停止态合同须从普通执行入口先核原事故再绑定实测起点，deploy重核，不写旧注册基线。停止态构建只读配置须核原事故身份，明确不是认证或运行模式验证，不切换来源。
- 路线真实导入E2E / calendar_plan_id / 导出HTTP200业务失败 / 缺少源工作簿：`docs/release-build-preflight-lessons.md#真实路线导入回归的源工作簿门禁`；在长构建或正式维护前核真实导出文件、源版本及关联资源，业务错误立即阻断该回归，不以登录或mock冒充；已明确的身份/范围答复持续有效。

- 多级 supersedes / 连续替代 / 终点依赖 / Unexplained superseded migration：`docs/release-agent-checklist.md#多级迁移替代链门禁`。核唯一无环后继链、终点执行或账本证明、依赖顺序，禁止重放历史 SQL。

- 后端多网络 / ERP出口 / Docker IP不唯一 / acceptanceNetwork：docs/release-agent-checklist.md 的后端附加出口网络发布门禁。只使用登记网并保留附加网络。

- 路线快照前瞻 / prospective / SOP_BINDING_MISSING / Unreviewed route snapshot supersession：docs/release-agent-checklist.md#路线历史快照前瞻后继门禁。固定后继及持续合同，历史保留与实际消费校验分离，不补数据或忽略未知后继。

# 已授权数据库事件与发布起点登记（2026-12-09）
关键词：MySQL EVENT、ERP定时启用、结构指纹差异、registeredOperationalEvents、reconciledBy、旧技术登录失败阻断登记。入口：[精确运维事件发布合同](../ops/spug/release-center/registered-operational-events.md)，执行入口：[发布检查表](release-agent-checklist.md)。
- Trigger：用户明确要求保留既有数据库事件，或登记现状被已完成技术复核的历史失败阻断。
- Preflight check：核用户授权、全量对象和事件元数据、同包测试源、零APPLY、执行窗口；历史失败核同包同环境的双向正式复核关联。
- Blocker：未知差异、非零迁移、窗口不足、登记缺失或漂移、复核证据缺失/跨包/跨环境/失败。
- Verification：原失败保留；事件完整hash与完整结构保持，剥离精确登记事件后的应用结构等于同包测试结构；实际SSH观察、186项相关回归和正式发布验收分别记录。
- Forbidden action：不删除/禁用/提前执行事件，不按名称泛忽略，不改包或SQLite伪造核销，不以单元通过代替服务器验收。
- Evidence：doc/tasks/20261208-latest-test-prod/operational-events/，私密完整事件和安装原件只留受保护目录。
