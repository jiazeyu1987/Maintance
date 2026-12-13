# 执行日志

BDD: 最新候选完整发布 -> Given 最新int_main提交838df3c8封存于tag2026-12-13-22-44-50；When同包完成测试部署与真实前端验收并标记tested，再晋级并经真实页面验收接受正式服；Then测试及正式服均运行该tag，真实业务入口开放，IMAGE_TAG/前后端镜像/健康/HTTP/schema合同与封存包一致。证据：JOB-7f9bb2a437、JOB-8c74540e01、JOB-8e563874b2、JOB-0b2c6f3508、JOB-0a49090ebd、JOB-d04f418b5f；test-page-review.md、prod-page-review.md和两份runtime-audit。

完成收尾：原生构建worktree C:/SpugHandoff/release/build/2026-12-13-22-44-50 已于构建任务验证删除；本任务专属app隔离worktree C:/SpugHandoff/release/app-latest-1213-followup，固定838df3c8、未产生新提交、未融合，ownership proof首次验证25923受控文件后移除，Git退出0、注册/物理路径均不存在；mt隔离worktree C:/SpugHandoff/release/mt-latest-1213-followup，固定f66f833e4c566d0ea66baf70cd8cfac24da6f7db、未产生新提交、未融合，验证6397受控文件后移除，Git退出0、注册/物理路径均不存在。其异步删除首次等待超时后仅重观察同一removalOperation，未另行发起删除。candidate-pin.json和*-cleanup.json保留证明。
主工作区C:/Users/D01021/Documents/ChatGPT/IntRuoyi 未快进/覆盖：发布前HEAD为63d2a23e；存在重叠未提交脚本及其他暂存/修改，因此安全保留现状。发布隔离worktree固定目标提交，用户请求范围通过已封存最新包完成；不声称主工作区同步完成。稳定Spug executor已用原命令恢复，身份PID45704；所有本任务release job/remote worker已终止，未启动/停止其他任务控制台。

GREEN: accept-prod -> PASS，JOB-d04f418b5f 于2026-12-14 00:07:20 succeeded；正式业务开放及技术/登录检查通过。
GREEN: final-runtime-audit -> PASS（test与prod）：独立重读.env IMAGE_TAG=2026-12-13-22-44-50，manifest绑定commit838df3c8，package/manifest摘要相同；两服backend/frontend实际镜像ID均与清单一致，backend health UP、frontend HTTP200、maintenance=false、source/runtime opening pending均false；两服schema及ledger各自匹配正式部署合同。测试schema b3e9f99e；生产schema b5ed9062，为各自已验证目标合同。结果 test-runtime-audit.json / prod-runtime-audit.json。

GREEN: experience-preflight -> PASS（正式开放）：同包技术验证、真实页面及preaccept运行核验均通过，已核实.env同步属于原生开放阶段；经Spug accept-prod执行，保留最终严格运行审计。不得直接改状态库、手动解除维护或伪造IMAGE_TAG通过。

正式真实页面6项检查通过，六项观察已逐项审查，详见prod-page-review.md。提前执行最终运行审计时IMAGE_TAG断言失败：观察releaseTag/镜像/健康已是新包，但.env仍是旧tag。核对实际finish_reopen合同，IMAGE_TAG由accept-prod开放阶段的release_runtime_metadata.align更新，随后同步backupSourceBinding；不是部署阶段更新。辅助预验脚本曾错误预期pending标记为true，实际标记仅开放尾部执行时创建，已据源码纠正；保留该失败说明。最终审计仍严格要求.env=新tag，不以预验READY_FOR_ACCEPTANCE替代最终PASS，不手改.env。

GREEN: promote-prod -> PASS，JOB-0a49090ebd 于2026-12-14 00:01:33 succeeded，原操作 OP-c754d775c94a1c8777c8 succeeded/worker stopped；同包技术版本/升级/真实登录全部通过。
GREEN: experience-preflight -> PASS（正式页面验收）：同包技术通过后从真实38084验收入口用既定admin身份，只读用户列表、注册证日期参数、版本说明；不使用接口替代UI、不写数据，全部浏览器观察逐项审查。通过后仅使用accept-prod原生开放入口。

正式晋级 JOB-0a49090ebd / OP-c754d775c94a1c8777c8 于23:55:58进入远端执行。恢复模式沿用已验证配置 direct-three-server-v1 / productionRecovery=external / externalRecoveryConfirmed=true，登记说明为“用户确认：正式服在发布前已有独立备份和恢复机制，本次三服发布不重复执行。”本任务未修改该策略；远端external-recovery.private.json仅记录该责任确认，不是新生成或本任务实测可恢复的备份。测试服本轮实际生成完整恢复资料；正式服不得在最终记录中误称重复生成完整备份。

GREEN: mark-tested -> PASS，JOB-8e563874b2，23:50:58；正式预检 JOB-0b2c6f3508 于23:52:51 succeeded。
GREEN: experience-preflight -> PASS（正式晋级）：用户明确授权测试成功后正式晋级；同一releaseTag、package/manifest不可变，测试部署/页面/运行态与mark-tested通过，正式空间、起点、事件绑定、迁移路径全通过。经Spug promote-prod原生入口执行恢复点和维护切换，跟踪原操作终态，不修改事件或省略恢复验证；页面验收通过后再accept-prod开放。

GREEN: test-page-review -> PASS_WITH_OBSERVATIONS，见 test-page-review.md；全部6项指定检查通过。正式事件合同审查/安装均PASS，仅同包绑定与引用变化；ACL/状态库保持，执行器同稳定命令已恢复（PID45704），未改远端事件。
GREEN: experience-preflight -> PASS（标记测试通过及正式预检）：本次同包测试部署、技术登录、页面审查与独立运行态全部通过；使用Spug真实入口mark-tested，然后检查正式目标前提，不重复构建或替换包。

测试独立运行核验 PASS，test-runtime-audit.json：manifest/IMAGE_TAG/双镜像一致，UP/200，maintenance=false。页面首轮误用已关闭的38084验收端口，保留失败；第二轮正常8081登录、用户管理、注册证列表GET成功，但验证器误定位旧TableQuickFilter。已核对固定源码实际采用 CategoryFilters 的“分类组合筛选与日期范围”，通过可见“此日或之后/之前”及组合查询验证日期参数，不要求产品不存在的控件。注册证真实列表为空，仅核验只读页面/请求，不宣称数据边界行为E2E通过；相关业务边界由本轮183项后端及24项前端回归覆盖。此前失败证据不覆盖。
GREEN: experience-preflight -> PASS（正式事件合同同包登记）：只读 review-event-binding PASS，现存事件与schema完全不变、applyCount=0；候选仅更新发布tag及审查引用。原配置摘要与闲置任务检查后，原子替换且保留ACL/备份，按同一稳定命令恢复精确识别的执行器；不改服务器事件、状态库或其他进程。

GREEN: publish-test -> PASS，JOB-8c74540e01 于 2026-12-13 23:44:31 succeeded；原操作 OP-f714f96ad03179d17fc3 succeeded、worker stopped，技术登录及完整迁移/启动验收通过。
GREEN: experience-preflight -> PASS（新包测试服页面验收）：固定 2026-12-13-22-44-50 / 838df3c8；真实 admin 登录、用户管理及注册证只读日期筛选、版本说明；全部异常保留审查，不以原生技术通过替代页面验证。运行态仅只读核对。

原生构建工作区收尾 PASS：JOB-7f9bb2a437.buildWorktreeCleanup 核验 25923 个受控文件、包/manifest 绑定后删除 C:/SpugHandoff/release/build/2026-12-13-22-44-50；gitRemovalExitCode=0、physicalPathExists=false、registeredAfter=false、producedNewCommits=false。独立源码验证 app/mt 两个 worktree 仍待本轮发布收尾删除。
测试服部署 JOB-8c74540e01 / OP-f714f96ad03179d17fc3 正在运行；只读原操作核验 worker running。原始 SQL 压缩恢复文件已达 8802166053 字节；尚不能以文件存在判断恢复点完成或部署成功。辅助进程探针最初误用 rehearsal 的 boot-id 身份格式，拒绝执行读取；按 operation_journal.process_identity 的真实 start ticks 合同修正后只读检查通过，未改远端发布或原操作。

GREEN: test-prerequisites -> PASS，JOB-df027ab411（23:09:38），本次固定新包的空间/资源、目标起点与迁移计划均通过。包 SHA256 1c91cd14098ea1e2fd1466c1b7a0537d3364563756c1a47020d55ed589d2f9ed；manifest SHA256 61ecb2c2d5ff2e20e2f688232f4942f2f7ee40fe49c39faae6056916861d5f5f。
GREEN: experience-preflight -> PASS（测试服发布）：用户已授权；仅固定新包到 172.30.30.58，使用正式 publish-test 入口执行停写、恢复资料、迁移和运行验收；无失败项绕过，无审查服动作。

GREEN: build-release -> PASS，JOB-7f9bb2a437，releaseTag 2026-12-13-22-44-50，固定 838df3c8；23:07:16 构建 succeeded。原生构建工作区 C:/SpugHandoff/release/build/2026-12-13-22-44-50。后端编译384.14秒、前端编译525.485秒并行；后端镜像122.641秒、前端镜像58.906秒；完整镜像/SQL/manifest/NAS原包封存通过。未改产品代码、未产生发布新提交。开始测试服独立预检与同包部署。

BDD: 最新候选页面 -> Given 838df3c8 同包部署成功、真实 admin 身份；When 菜单进入用户管理及注册证页面，读取真实现存数据，分别应用批准日期起始/截止筛选并打开版本说明；Then 必需 GET 业务 code=0、日期操作符分别大于等于/小于等于、请求日期边界准确、页面无业务错误且版本/源码匹配。本场景只读，不验证删除/上传或工作台完整业务；无 mock，无产品改动。

构建预检 JOB-4fe8c3680b 总体 FAILED：本机工具、磁盘、基础镜像、NAS、固定来源及 test/prod SSH、health、空间、writer/recovery、验收网络全部 passed；backup SSH/writers/recovery/acceptance 失败，其身份差异属于已停止的备份恢复任务，本轮不发布审查服。原失败保留，不改登记或结果。依据本轮仅测试→正式授权，仅该环境动作阻塞；正式构建入口仍校验三服登记的不可变台账和源，测试/正式各自部署门禁不可绕过。
GREEN: experience-preflight -> PASS（本轮构建及后续测试→正式）：源码 838df3c8、必要定向回归和实际 migration_inputs 通过；原正式任务已开放终结，无 running/queued 作业。新 build-release 使用原正式入口创建任务专属干净 worktree，完整后端/前端镜像、数据库合同和清单封包；未启用构建期提前停写，保持原默认设置。不执行审查服发布/恢复。

原正式开放 JOB-edfb3b01d9 succeeded（2026-12-13 22:40:09），同包旧版本 prod-accepted，后台完成开放后的健康、结构、台账、来源同步核验。
SQL 登记测试 5 项通过。旧文档的全目录 migration-policy 命令将已登记 source reference 当迁移，因 20261009_mes_edhr_source_creation_binding.sql 无迁移元数据失败；保留原日志。随后执行实际封包同一入口 intruoyi_build.migration_inputs：975 个迁移、9 个引用、1350 个产物，通过。未修改旧 SQL、目录归宿或验证规则。
实时 ls-remote 再核远端仍为 838df3c8；新构建只读预检 JOB-4fe8c3680b 已通过真实 Spug 页面提交。

GREEN: frontend -> PASS，838df3c8 的 4 个变更测试文件共 24 项通过，无失败/跳过；命令、日志 SHA 见 frontend-result.json。
GREEN: backend -> PASS，标准 Maven -pl bpm,dcc,mes -am test，6 个变更测试类共 183 项通过，无失败/错误/跳过；命令、日志 SHA 与逐类计数见 backend-result.json。
正式旧包真实页面验收 PASS_WITH_OBSERVATIONS，详见 old-production-page-review.md。首轮验证器文案不匹配保持失败证据；修正为已提交组件的真实文案后重跑通过，不修改产品或跳过版本核验。准备经真实 Spug 界面提交 accept-prod。

GREEN: experience-preflight -> PASS（接管正式开放验收）：原 JOB-06e392005d succeeded，远端 OP-2e3e4d13ab5bc5874f0c succeeded/worker stopped。只验同包 2026-12-13-20-12-11 的真实登录、用户管理真实数据、版本与说明；界面验收通过后使用正式 Spug accept-prod，不将此当作最新 838df3c8 交付。只读场景预先阻断非登录写请求，全部浏览器异常逐项评估。
BDD: 接管开放 -> Given 原晋级成功且绑定同包；When 真实前端登录、用户页面和版本验收成功并通过 Spug 验收；Then 原生产作业正常开放，后续再发布新候选。

2026-12-13 用户确认其他发布对话已停止，本对话为唯一执行者。接管原 JOB-06e392005d 的观察和必要收口，禁止重复派发；继续最新 838df3c8 的独立验证。新 worktree：C:/SpugHandoff/release/app-latest-1213-followup（838df3c84d00e8cef0d9ac584478144e632715c0）、C:/SpugHandoff/release/mt-latest-1213-followup（f66f833e4c566d0ea66baf70cd8cfac24da6f7db）；均未产生新提交，未删除。

前两轮完成了正式晋级失败定位（candidate differs），属于有新证据的progress；尚未完成用户目标。
用户本轮“继续”授权完成复核登记及后续晋级。只读发现原sixstep任务文档再次更新，通过list_threads/read_thread实际确认“备份恢复 (2)”当前inProgress并正在处理同一候选。因此此前接管该任务文档的归属判断有误；本轮不再编辑或恢复它的文档，不修改其配置/进程，建立本对话跟进记录。
GREEN: experience-preflight -> PASS（只读协调与独立核验）：执行器合同修复和发布保持单一owner；等待具体活动对话/原生作业，禁止重复写操作。当前测试服已发布，本候选正式晋级原失败JOB-00b0f265bc保持；候选来源aaea81e9a9a3de668905aaf977656e6ffa181a75。

实时经127.0.0.1:7890执行ls-remote确认最新int_main=838df3c84d00e8cef0d9ac584478144e632715c0；本机对象存在，较aaea81e9多a46b856969、cc4cfe3f1b及合并提交。范围不缩为旧包发布，固定本候选做独立源码准备。主工作区存在其他任务已暂存源码，先记录状态和差异、fetch，不覆盖或强制合并；若ff-only会碰这些路径则只更新远端引用和新worktree，不把旧HEAD当成已同步。
GREEN: experience-preflight -> PASS（本轮新隔离源码准备）：只用新提交内容、新目录app-latest-1213-followup及mt-latest-1213-followup；不启动本地服务、不改共享依赖、不重启执行器、不提交服务器动作。构建/验证命令、目标提交、新提交/融合和删除状态后续记录。
