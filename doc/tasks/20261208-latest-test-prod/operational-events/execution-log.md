# 执行记录

实现a28d1cf8已提交；稳定安装分支基于实际字节匹配的2db8d911创建专属mt-events-install-1208，同一修复回移产生219577b0，163项回归及真实SSH/MySQL完整观察PASS。两次合并冲突均只在before_stop邻接处：稳定版本保留原停写逻辑，主线保留已合并preparation分支，二者均加入同一精确事件回执。没有引入并行功能到稳定安装树。
GREEN: experience-preflight -> PASS；两条已提交实现需合入维护int_main；在隔离主线候选整合后先核树与a28d1cf8完全一致、再次回归，再对主工作区只快进，保存全部既有改动及staged指纹，路径有交集即阻止覆盖。

REGRESSION: 163项PASS；包含新事件合同/完整执行器、直接三服、运行态、技术验收、预检、数据库合同和测试尾部恢复。test_source_binding_entry在未改基线同样2项NameError，原因是AST隔离fixture遗漏verify_database_contract；补齐显式单元依赖并断言其before-backend/public-open调用，未修改产品校验。
真实只读验证初次远端AttributeError，定位登记远端Python 3.6不支持datetime.fromisoformat；改为单一路径严格strptime时区解析，无fallback。复跑完整SSH Runtime.observe及MySQL元数据PASS：全schema95794bdb、应用schema7ab89a23恰等同包测试验收，APPLY=0，事件原件未改。
现行4个需修改核心文件与维护提交2db8d911961834daf930e15caf1178b378516d58的Git原件字节完全一致。将先提交主线实现，再在该精确稳定基线上创建本任务安装worktree承接同一修复并回归/提交/融合，安装仅本修复依赖闭包；不顺带安装尚未启用的并行构建功能。

工作区已创建：C:/SpugHandoff/release/mt-operational-events-1208，基线f064d37b、分支codex/registered-operational-events-1208，初始clean。
RED: python -X utf8 -B -m unittest test_registered_operational_events -> FAIL，缺少已登记事件合同模块。
GREEN: 同命令 -> 9项PASS；完整元数据、数据库身份、全schema摘要、仅应用schema、零迁移、候选绑定及窗口拒绝通过。
RED: python -X utf8 -B -m unittest test_operational_event_workflow.OperationalEventWorkflowTest -> 3项FAIL，旧执行器到部署后才发现schema不一致，且不能在副作用前拒绝应用schema漂移。
GREEN: test_registered_operational_events + test_operational_event_workflow.OperationalEventWorkflowTest + test_direct_release -> 31项PASS，现行直接发布回归保持。同包测试证明原件保持；新增目标事件证明单独绑定完整目标schema，接受阶段必须重新观测。
这些为单元边界测试，不代表真实服务器发布/页面验收。正在补充窗口和配置移除拒绝、真实只读对象核验与依赖安装验证。

用户确认保留ERP次日05:00计划；时区配置也为用户新增。父任务已完成测试服同包验收，正式未部署，原调度已恢复。原正式预检失败保持。
BDD: 保留已登记运维事件 -> Given 精确授权和完整对象合同，When 零迁移晋级，Then 应用结构一致且目标事件完整保持。
BDD: 拒绝漂移 -> Given 未登记事件/未知字段变化/错误数据库/迁移/执行窗口冲突，When 发布准入，Then 副作用前拒绝。
GREEN: experience-preflight -> PASS；读取worktree-memory、release-agent-checklist与父任务适用门禁，先在独立维护worktree完成设计和TDD，验证前不安装、不修改服务器。

GREEN: experience-preflight -> PASS; committed dependency closure, both 184-test suites, real read-only event proof, idle state, exact original process/files/config, SQLite backup, atomic replacement and ACL probe verified. Install only five runtime files and the approved event registration.

GREEN: experience-preflight -> PASS; installed identity/state preserved, fresh real production origin matches reviewed complete schema and exact approved event, original services healthy, approved window valid; registering only production through official action.
# 登记时发现既有技术复核关联未被采用
2026-12-08 23:55：官方register-targets返回409，未生成登记任务、未停服。只读证据确认JOB-78497d264b的登录取证失败已由成功的JOB-974b9f97d6正式技术验收核销（reconciledBy/superseded），但登记入口仅检查resolution字段，遗漏现行技术复核合同。保留原失败，修复登记入口读取并严格验证既有复核关联；不改SQLite或伪造resolution。
BDD: Given 同包同环境的旧部署仅登录失败，且后续正式技术复核成功并双向关联，When 登记已审查现状，Then 接受真实复核证据并保留原失败；缺失关联、校验失败、跨包跨环境、旧版本或非技术失败继续拒绝。
设计约束检查：fallback/降级/吞异常=否；根因长期维护=是，统一登记门禁和正式复核语义；临时绕过=否。沿本任务两个已归属隔离worktree执行RED/GREEN/回归、提交、融合和空闲安装；未通过不得正式发布。

GREEN: experience-preflight -> PASS; committed dependency closure, both 184-test suites, real read-only event proof, idle state, exact original process/files/config, SQLite backup, atomic replacement and ACL probe verified. Install only the committed registration guard; preserve existing configuration and all original records.

GREEN: experience-preflight -> PASS; installed identity/state preserved, fresh real production origin matches reviewed complete schema and exact approved event, original services healthy, approved window valid; registering only production through official action.
# 正式预检重新通过
GREEN: registration修复RED为已核销历史仍被拒绝；GREEN/REGRESSION两个隔离树各186项PASS、零skip。af5664b9稳定安装提交、e4f5acd7融合提交；int_main快进验证并保留10144项既有脏文件指纹。原子安装仅intruoyi_executor.py，配置不变，SQLite历史指纹不变，新稳定执行器PID62800/createTime1796745722.7551324。
GREEN: 官方只读登记JOB-f5ae834127 -> succeeded；同包正式预检JOB-0336c9ae8d -> succeeded。初次409及JOB-10152f0488旧失败完整保留。
GREEN: experience-preflight -> PASS；同包测试验收及mark-tested已成功、正式新起点/迁移计划和精确事件合同通过、当前无活动发布；现通过真实前端暂停原启用调度并保存独立events-attempt回执，随后新鲜排空再同包晋级，05:00事件保持。
# 正式原调度暂停及排空
真实前端重新读取36项完整调度，原启用7项5624/5623/5621/5620/5610/5609/5601逐项暂停并读回PASS。7条观察逐项检查：0/1外部百度统计连接关闭；2/3/4既定只读边界拦截workbench/context POST；5/6外部测试头像HTTP502。与调度写入和返回核验无关，不宣称这些外部资源可用。2026-12-08T16:10:39Z fired=0、runs为空、transactions=0、enabled=0。使用新回执执行同包promote，旧暂停/恢复回执保留。
# 正式同包部署成功，尚待页面与开放
2026-12-09 00:17:33，JOB-b85dd87d67 succeeded，远端OP-6c618f9887ec44f7aa4e succeeded、worker stopped。版本/双镜像、完整迁移/启动与真实浏览器登录通过；同包tag2026-12-08-19-27-35不变。正在维护验收入口进行九项真实只读页面检查，尚未accept-prod、尚未恢复七项原调度，不宣称整体完成。
# 同包正式开放与保全验证完成
GREEN: accept-prod JOB-fc0bed1e7b -> succeeded；独立verify-release.py prod核operation SUCCESS、manifest和包摘要、IMAGE_TAG、双镜像、UP/200、非维护和无pending全部PASS；每阶段10项数据库合同齐全。
GREEN: verify-preservation.py -> PASS，DCC_WORKFLOW_ZONE_ID=Asia/Shanghai、完整事件metadata摘要a679e5c1e99795c928e55d1667db285f80f74732c5846886f4d22d6e21155ba0与发布前逐字段一致，完整schema95794bdb保持。事件尚未执行，05:00计划保留。
GREEN: 真实前端恢复原7项调度并逐项读回PASS，36项清单完整。恢复页面7条观察0/1外部百度统计、2/3/4既定只读拦截workbench/context、5/6外部头像502均与已审查暂停场景一致；调度请求与读回正常，保留原件且不扩大验收范围。
GREEN: collect-final-evidence.py -> PASS，两服同包prod-accepted。任务ready_for_closeout，开始仅自有worktree正式清理。
# 本机工作区收尾进度与端口登记
四份维护worktree已正式清理，app-latest-1208已逐一核25785个受控文件并按原删除worker完成；最终Git无登记且物理目录不存在。槽位释放首次只读检查失败：PowerShell原GetFullPath解析相对.git落到维护仓登记，未写任何登记；改为git -C已确认应用根 --path-format=absolute --git-common-dir取得真实共享Git目录后，精确槽11/分支/路径核验通过。仅本任务登记active=false，其他登记序列化保持，无8092/48092监听。失败原件保留，未触及维护空登记。

## 最终验证与收尾（2026-12-09）
应用固定35a83ceba64528fa967a1bad10fc396153387783（上游589e9918及两项测试修复），隔离后端1177项、前端218项、迁移965项通过。维护修复主线e4f5acd7、稳定安装af5664b9，两树186项回归0skip；全部实现提交已融合。
同包2026-12-08-19-27-35：build JOB-2c2b0a007d、publish-test JOB-4f4f0af6df、mark-tested JOB-656d8fdebc、promote-prod JOB-b85dd87d67、accept-prod JOB-fc0bed1e7b均成功。正式OP-6c618f9887ec44f7aa4e SUCCESS且worker stopped。包SHA bb4331705a02129837619921c2472f9e9a3da8d18aea813c94eba8acd2896e34，manifest SHA 8d1d8e2d5ade5f9fe0aff64e12fb9564918079848c348c4b7969c9b9b245d01f。
两服manifest/IMAGE_TAG/双镜像/UP/HTTP200/非维护/无pending独立复核PASS；数据库合同每阶段10项；各9项真实只读页面检查PASS，外部资源和只读边界观察逐条保留。排产和证书列表实际为空，验收不覆盖业务行写入或签名初始化。
原调度测试8项、正式7项真实前端逐项恢复。正式Asia/Shanghai与intruoyi_erp_plan166_enable_20261209_0500完整元数据保持，计划未提前执行，05:00自动启用仍由原事件负责。
工作区精确清理：app-latest-1208、app-repaired-1208、mt-latest-1208、mt-repaired-1208、mt-operational-events-1208、mt-events-install-1208、失败构建build/2026-12-08-19-16-10均已删除且Git无登记；成功构建build/2026-12-08-19-27-35亦已删除。新提交均合入对应int_main并在合并树验证；生成物由正式清理器核验，旧失败保留。端口槽11已释放，未启动本地业务进程。稳定执行器PID62800/createTime1796745722.7551324，cwd=C:/SpugHandoff/release/source/ops/spug/release-center，18112监听及实际源码摘要PASS。
本任务范围止于测试和正式服，未发布备用服；正式恢复沿既有external合同，不声称本轮重新制作全量备份。新并行构建功能没有随本次修复安装，不以本轮发布推断其已启用或提速。
