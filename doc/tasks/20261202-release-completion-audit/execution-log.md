# 执行记录
CONTINUATION_PROGRESS: 前轮完成源码同步/独立检出/登记失败复现/两服只读预检与协调；本轮原应用turn仍active，未重复修复或构建。已读应用交接草稿，隔离MySQL使用真实DDL+历史SQL和合成消息，不能称真实业务E2E；完整追溯/申请审批下载/通知业务链真实页面记录尚缺。前端129与注册证Java29已回报通过，追溯Java待终态。发布基础页面与变更必要验证分别记录，按既有“业务问题由IntRuoyi处理”分工不补造业务数据。
VERIFIED_WAIT: 更新Git代码原turn01a23446-1f53-74d3-9f7b-145560f19dd9实时active，游标284；已回报真实历史模板两次迁移一致、旧消息共享/租户表逐行不变、952项解析及前端129项通过，Java测试继续。此为应用自述进展，固定提交和原始证据待交付后独立核验；尚未称候选可发布。当前发布中心无queued/running任务。
RED: 当前实装intruoyi_build.migration_inputs(Path.cwd())在固定8fd独立worktree实际调用 -> SourceCatalogError，明确同一通知SQL未登记；与全量登记测试一致，非服务器数据阻断。新构建未提交，任务保持in_progress等待应用修复并继续发布。
WORKTREE_READY: 会话53140 exit0，完整25580文件检出8fd80e7a9，实际status无改动。
RED: 独立worktree执行Python312 -X utf8 -B -m unittest scripts.preflight.test_release_source_registration -> 5项1失败，明确缺20261201_dcc_registration_certificate_number_label_notify_template.sql归宿登记；不提交无效构建。
READONLY_TARGET_PASS: prebuild-targets.py以固定8fd工作区已提交预检、正式validate和真实SSH分别查询test58/prod57，新增通知模板预检均TARGET_PREFLIGHT_PASS。证明现有共享及租户模板身份满足准入，不代替登记修复/迁移测试/业务验证。分环境私密证据prebuild-8fd80e7a9-test/prod.json。
COORDINATION: 已按原分工和既有消息授权通知“更新 Git 代码”核新增通知SQL登记与迁移回归，并提供反向追溯/下载审计/通知业务验证证据。独立worktree检出会话53140仍活跃推进至99%，不重派。服务器尚未暂停或新发布。
SOURCE_UPDATE: 7890真实远端8fd80e7a9d52e32e1a2606c2dd41b972c6c15e63，主线ff-only同步成功、端口守卫PASS，原脏资料保留。新40文件涉及反向追溯显示、注册证通知/下载审计及一份新SQL；两服仍224109/fec且UP/200。新目标冻结8fd，不追逐构建中未来提交。
GREEN: experience-preflight -> PASS；已读worktree-memory/restrictions，按既有发布/访问/页面门禁创建全新专属预检worktree C:/SpugHandoff/release/app-audit-20261202，完整检出固定8fd提交，不启动服务或纳入主工作区脏数据。先核新SQL登记及预检、变更验证证据，再构建新包。
前轮分类：progress，完成两服真实发布、验收、调度恢复、工作区清理和限定记录推送。当前重新激活后先独立只读审计，无重复派发。

## 2026-12-02 旧晋级确认复核
用户回复确认晋级 2026-11-30-01-34-36。同一任务链记录显示后续 2026-12-01-22-41-09 已完成两服发布；先只读核验现场，禁止将迟到确认自动解释为降级授权。当前新代码发布准备保持原记录，不混用发布包。

CONTINUATION_PROGRESS: 前轮只读确认迟到旧包批准已被后续发布覆盖；本轮继续活动两服目标。实际远端和主线已为96c5802730548369802acf9966aada1647c8783e，专属worktree更新至该提交，5项登记测试PASS，实装发布器952迁移/9检查解析PASS，新提交两服真实只读模板预检PASS。应用交接记录Java254和前端129通过，完整业务E2E未执行，不以此冒充完成。
GREEN: experience-preflight -> PASS；本轮仅固定96c580273构建，同包经测试验收再晋级57，不操作59、不补业务数据；构建来源为干净专属worktree，构建器另建本轮专属build worktree。

BUILD_SUBMITTED: 唯一构建JOB-e18ba6a089，固定96c580273；build-live于2026-12-02T01:21:14Z确认running、原executor PID66112存活。尚无releaseTag，不重派；服务器继续224109旧包服务。应用线程原turn已completed并交付同SHA。

BDD: 新下载流水发布冒烟 -> Given 已发布候选且admin真实登录，When 从系统管理操作日志选择注册证下载流水，Then 当前租户查询成功、字段可见、无业务错误；允许既有数据为空，不新增或下载业务文件。该检查不代替申请审批下载/通知完整E2E。

VERIFIED_WAIT: 2026-12-02T01:25:18Z原JOB-e18ba6a089仍running，进入freeze-source，实际Git子进程10292/51004/69992；新releaseTag=2026-12-02-09-24-50。未重派。已固化acceptance-scope.md并在三入口私密Playwright脚本增加下载流水真实下拉查询，node --check全部PASS，实际页面仍待部署后执行。原监测session11339继续运行。

GREEN: experience-preflight -> PASS；构建期间执行测试服旧版本224109真实登录只读基线，已读login-access与页面规则，使用受保护凭据，脚本预声明拦截非必要写入；证据仅证明部署前账号可用，不算新版验收。前轮分类progress（固定tag、验收范围及脚本准备），本轮原构建仍活跃不重派。

PREDEPLOY_LOGIN: 测试58旧包224109真实页面登录PASS，私密pages-test/login-baseline.private.json保留2条原始事件，均关联hm.baidu.com/hm.js连接关闭：requestfailed及其console。当前固定源码tongji/index.ts证明用途为浏览量统计，main.ts注明百度统计；登录和权限响应真实成功，记录为仅登录基线PASS_WITH_OBSERVATIONS，不扩大到业务页面。维护侧评估，统计外连问题保留待办。
VERIFIED_WAIT: 2026-12-02T01:27:36Z原构建已从freeze-source进入migration-policy-and-history，真实子进程python PID72588活跃；原JOB-e18ba6a089及监测session11339未替换。

VERIFIED_WAIT: 2026-12-02T01:29:55Z原JOB-e18ba6a089 compile-backend运行中，实际Java PID66492 CPU由3.20秒增长到125.58秒，非仅状态文件推断。原监测session11339继续；未暂停服务器调度、未提交部署。

GREEN: experience-preflight -> PASS；在原构建持续运行期间执行正式57旧包224109只读真实登录基线，沿用授权芋道源码/admin受保护配置和事前只读边界；不暂停调度、不改变业务。结果不替代新包正式验收。

PREDEPLOY_LOGIN_PROD: 正式57旧包224109真实登录PASS，pages-prod/login-baseline.private.json仅2条事件，分别为hm.baidu.com/hm.js连接关闭及对应console。逐条核对原始来源，源码tongji插件为浏览统计，登录/权限响应成功；仅登录范围PASS_WITH_OBSERVATIONS，统计外连问题保留。未称新版页面验收通过。
VERIFIED_WAIT: 2026-12-02T01:33:41Z原JOB-e18ba6a089及Java66492运行，CPU280.11秒；持续编译，无终态或错误。本轮完成正式登录基线，分类progress，同时存在原构建verified wait。

VERIFIED_WAIT: 前轮完成两服部署前真实登录，本轮原JOB-e18ba6a089已从后端编译推进至install-frontend-dependencies；后端exec.jar生成，2026-12-02T01:38:32Z实际node53060存活。未重派、未部署，继续同tag092450。

VERIFIED_WAIT: 原构建已完成前端1119项依赖冻结锁文件安装，2026-12-02T01:41:26Z进入compile-frontend，node58364存活；后端已完成，镜像及封存包仍未完成。继续原JOB-e18ba6a089/监测session11339，无服务器部署和停调度。

VERIFIED_WAIT: 前轮后端完成及安装推进，本轮2026-12-02T01:46:51Z原JOB-e18ba6a089仍compile-frontend；node58364 CPU从1.875增至81.4375秒、esbuild60536运行。直接核cwd为本tag专属IntRuoyiFronted，IO读169MB以上，未生成最终dist，不把进程活跃等同构建成功。继续原session11339，不重启或重复构建。

VERIFIED_WAIT: 前轮与本轮原JOB-e18ba6a089持续运行；node58364 CPU增长到537.42秒后自然退出，进程检查因该PID消失exit1，仅为观察竞争非构建失败。原监测2026-12-02T01:56:17Z已确认进入build-complete-images，前端编译完成，不重启。状态读取延迟均重新等待原session。

IMAGE_PROGRESS: 原tag092450后端镜像已真实docker image ls可见，短ID44d3dc172272、677MB；前端镜像尚未列出。原JOB-e18ba6a089处于build-complete-images，Docker/buildx16548/12404运行。仍未宣称包封存或部署成功；原监测session11339继续。

VERIFIED_WAIT: 2026-12-02T02:11:37Z原JOB-e18ba6a089进入export-original-package，Docker64876存活。backend-artifact-contract.json status/offlineCli均passed且绑定本job/tag/镜像44d3dc172272；前后端release-info均绑定96c580273与092450。导出临时tar仍0字节，尚无封存manifest/package摘要，不提前部署。原监测session11339保持。

SEALED: 原JOB-e18ba6a089已封存092450/96c580273，release.tar728442880字节，packageSha256=5a23f00b2db15daa399f3bf3973234af08426cecaac87c99742fddcbe107c2f7，manifestSha256=1e422506de6b83e17561f30f37b31837a3b3cc282a25bf648ccc78fb0624c88c。镜像归档ID backend acec069b7f06fa30c7de954fc1642e3717f654a25a7f7771ea00fa6380067f5f/frontend4c9c6748a2531db108348ddd74d390eb3957e3776f65dfb29e4ae4b1963e4f13；localImageId为本机容器存储身份，正式archive_image_identities按导出归档核镜像ID。原job仍running，cleanup回执尚无；源码证实该step先清理工作区再publish_nas，不能把阶段名当NAS完成。继续原session11339。

VERIFIED_WAIT: 2026-12-02T02:20:42Z原JOB-e18ba6a089与原executor66112仍running，sealed包不变且无cleanup回执。两次直接进程计数显示read_count105098066→105103792/read_bytes519020833981→519027994595，实际读操作继续。源码核清理器先_inspect完整文件后才保存before_remove回执；不凭无回执宣称挂死、不并发删除、不重建。前轮与本轮均为同job verified wait；监测session11339继续。

VERIFIED_WAIT: 本轮原JOB-e18ba6a089持续running，无cleanup回执及错误。直接进程66112 read_bytes由519027994595增至519130746904，read_count105119215，IO继续；清理源码_generated_links逐目录lstat及_inspect逐源码hash，无旁路删除。原监测11339保持；同一等待不是三轮真实阻塞，尚无可安全替代动作，不重建不重派。

CLEANUP_PROGRESS: 原JOB-e18ba6a089已产出buildWorktreeCleanup.status=verified，commit96c580273、ownershipVerified=true，固定路径C:/SpugHandoff/release/build/2026-12-02-09-24-50。2026-12-02T02:30:16Z出现Git30960/69328，正在正式工作区删除，尚未passed。前轮verified wait，本轮取得清理核验新证据继续同包。

CLEANUP_LIVE_WORKER: 只读git worktree list确认本tag登记仍在但.git已删除（prunable），目录已部分移除；不得并发prune/删除。全机精确命令目标匹配发现原Git worker69328仍running（ppid30960，createTime1796178519.8513172），即使executor.children不再显示也非终结。其other_count831125，CPU1.140625；原job仍running。自查Python64604属于观察命令自身不算清理worker。继续原worker，不因超时表象重试或重建。

BUILD_FAILURE: 原JOB-e18ba6a089于02:40:33Z终态failed，原因git worktree remove180秒超时。完整原Git69328已退出，真实worktree登记移除且物理路径不存在。封存原包及其摘要保留。GREEN: experience-preflight -> PASS；按原包恢复入口resolve-task retry绑定原job/tag继续清理回执及NAS上传，不重新编译、不修改包、不改失败历史。

RESUME_SUBMITTED: 正式原包重试JOB-15499ef5aa已running，绑定原JOB-e18ba6a089/tag092450。新监测session38608，旧监测11339已自然结束。02:42:32Z确认原执行器66112活跃；等待完整包hash校验/清理回执补全/NAS复制，未部署服务器。

RECOVERY_SUCCESS: JOB-15499ef5aa于02:45:44Z succeeded，原封存包校验和NAS复制完成；原build失败保留并关联恢复。原buildWorktreeCleanup现passed，registeredAfter=false/physicalPathExists=false，无新提交；verifiedTrackedFiles=0是恢复时目录已缺失，不冒称此轮重新核源文件。GREEN: experience-preflight -> PASS；启动本tag测试58正式check-prerequisites，继续原包，同提交，未停调度或部署。

TEST_PREFLIGHT_SUBMITTED: JOB-d4b441d410 running，tag092450/test，监测session4313；02:48:44Z已从原包全部摘要进入NAS认证读写检查。原恢复任务15499 succeeded，原构建失败历史保留。尚未暂停调度或部署。

TEST_PREFLIGHT_SUCCESS: JOB-d4b441d410于02:54:06Z succeeded，同tag092450。GREEN: experience-preflight -> PASS；按server/login/release/page规则通过真实页面暂停测试58原启用调度，保存精确原始ID清单和逐项回执，随后真实只读排空核验。不影响正式57，不取消新同步任务，不补业务数据。

TEST_PAUSE_PASS: 真实页面36项盘点，原8项5624/5623/5621/5620/5610/5609/5601/5600已暂停并逐项读回。7条观察已逐条核实际请求/源码用途，统计2/context保护拦截3/外部头像502共2，必要调度动作全部成功，私密review保留PASS_WITH_OBSERVATIONS。DRAIN_WAIT: fired0/runs空/enabled0，但事务3260472仍RUNNING，age519秒、rows_modified633390，连接115733，账号intruoyi_recovery来自172.29.235.25:54922。实际事务增长，不KILL不提交部署；本机连接未发现54922，来源尚待定位。预检 succeeded不代替排空。

DRAIN_PASS: 2026-12-02T03:00:15Z真实测试58 fired0/runs空/transactions0/enabled0，原大事务自然结束，未终止连接或改数据。前轮进展为预检和页面暂停及事务定位，本轮满足排空条件。GREEN: experience-preflight -> PASS；按同tag092450正式publish-test入口部署，保留原8项调度恢复清单；禁止59/补业务数据。

TEST_DEPLOY_SUBMITTED: JOB-01425529b5/tag092450正式publish-test运行，监测session62559。03:04:11Z已从verify-package进入check-target-origin，原执行器66112活跃。测试原8项调度仍按回执暂停；事务于提交前为0。正式服尚未改动，本轮progress为真实排空通过和唯一测试发布提交。

TEST_REMOTE_LIVE: JOB-01425529b5进入remote-deploy-starting-side-effects；实际远端OP-79ddabcf5f39e358df91/worker5649 running，恢复SQL gzip已866983002字节，docker exec13814继续读取。前后端旧容器已停止，候选尚未切换。当前仅selected prospective-precheck PASS，不冒称9项全量合同；后续仍需迁移后及开放前全量验收。原监测62559保留，不重新发布。

VERIFIED_WAIT: 原测试OP-79ddabcf5f39e358df91/worker5649持续running，恢复SQL由866983002→2673798855→7996503522字节，实际IO推进；旧前后端停止且candidateImage=false，当前只有selected prospective-precheck通过。继续原JOB-01425529b5/session62559，不重复部署或把恢复文件增长当完整备份成功。测试8项调度待发布后原样恢复，正式未操作。

TEST_MIGRATION_PROGRESS: 原OP-79ddabcf5f39e358df91仍running，recovery-record336859字节、volume0=20613120/volume1=9685760000及SQL7996503522均出现；迁移后after-migrations与prospective-readiness scopeall9项PASS。实际candidateImage前后端均true，backend running=true/frontend false，不能据此称UP或部署完成。继续原JOB01425529b5/session62559，等待健康及开放。

TEST_REMOTE_SUCCESS: OP-79ddabcf5f39e358df91 succeeded at 03:36:59Z; candidate frontend/backend running; after-migrations, prospective-readiness, before-backend-open and before-public-open all 9 contracts PASS. Fresh observe confirms UP/200, maintenance=false, openingPending=false; executor JOB014 still completing technical verification. GREEN: experience-preflight -> PASS; proceed real test-page read-only acceptance under existing scope, preserve all browser observations.

TEST_PAGE_ACCEPTANCE: menu 7/7 and print integration 4/4 PASS; 7 and 5 raw observations individually reviewed as nonblocking (external analytics, predeclared workbench context interception, decorative external avatar). Current new download-audit real dropdown GET code0/list empty is valid read-only existing-data result. No business data fabricated, no full business/physical printing claim. GREEN: experience-preflight -> PASS; restore exactly original eight test schedulers through real UI and verify each state.

TEST_SUCCESS: JOB-01425529b5 succeeded; package stage=tested via formal publish-test, technical checks passed including remainingApplyCount0. final-runtime PASS for same archive image IDs/manifest/IMAGE_TAG/UP/200/nonmaintenance. Restored original eight schedulers; live enabled8, fired0/runs empty/trx0. GREEN: experience-preflight -> PASS; begin same-package production prerequisites; no new build, no59, no business-data repair.

PROD_PREFLIGHT_SUBMITTED: JOB-575c795941 running, promote-prod prerequisites for same tested package092450; test restored and runtime PASS. Continue existing approved independent external production recovery strategy, do not claim new full prod backup. Await official preflight before scheduler pause/deploy.

TEST_MIGRATION_BINDING: notification migration20261201_dcc_registration_certificate_number_label_notify_template APPLIED, sha6d835725bedfdb3a7a611ad1594b3dba7d7c96bf9b8484f01d0c926f882e354f; backupSourceBindingPending=false, read_only/super_read_only=false, identityConflictCount0. Actual test evidence covers final binding beyond health-only checks.

PROD_PREFLIGHT_SUCCESS: JOB-575c795941 succeeded at03:55:39Z for tested tag092450. GREEN: experience-preflight -> PASS; existing user authorization covers PROD57 same-package promotion. Real frontend inventory/pause original enabled schedulers with task-specific receipt, then confirm no fired jobs/active sync/transactions before submitting unique promote-prod; preserve exact restoration list.

PROD_DRAIN_PASS: actual UI inventoried36, paused original7 IDs5624/5623/5621/5620/5610/5609/5601 with persisted receipt and readback. Seven observations individually reviewed; only analytics/context-protection/decorative avatar, required controls PASS. 03:57:21Z fired0/runs empty/transactions0/enabled0. GREEN: experience-preflight -> PASS; submit unique same-package promote-prod, preserve task attempt recovery and original scheduler restoration receipt.

PROD_PROMOTION_SUBMITTED: JOB-78497d264b running for same tested092450/96c580273. Production original7 remain paused with exact restoration receipt; no additional request or rebuild. Continue original job through maintenance acceptance before public opening, then restore seven. Testing complete; overall goal remains in_progress.

PROD_REMOTE_PROGRESS: OP-a4e409a2fc32a3fbba52 started04:10:44Z, actual worker18219 running. New candidate backend running and frontend stopped, after-migrations and prospective-readiness scopeall9 contracts PASS. Independent external recovery mode: no new local recovery archive, not a full-backup claim. Wait original JOB78497d264b/session11880 for health and maintenance acceptance; original7 scheduler receipt retained.

PROD_MAINTENANCE_READY: original OP-a4e409a2fc32a3fbba52 succeeded04:13:42Z; public frontend intentionally stopped pending controlled acceptance; official job technical-upgrade underway. GREEN: experience-preflight -> PASS; real login/menu7/download-audit/version/changelog and print-integration4 smoke at configured prod maintenance38084, same tag/source; preserve observations and do not open public until all gates satisfied.

PROD_MAINTENANCE_PAGES_PASS: real maintenance38084 menu7/7 and print4/4 passed same092450/96c580273. Actual operation log20 records and download-audit dropdown querycode0/list empty verified. Seven/five events individually reviewed analytics2/context-interception3/avatar2; no necessary path failure. Public opening still waits official deployment terminal success and formal accept-prod.

PROD_TECHNICAL_FAILURE: JOB78497d264b failed only technical login; actual deploy OP succeeded, version/upgrade passed UP/200/remainingApply0 in maintenance. Independent menu7 and print4 actual UI passed. Formal CLI left only zero-byte snapshot, no screenshot/auth proof; sanitized wrapper drops underlying error so exact cause remains unknown, not declared credential/product failure. Inspected formal verify-prod recovery contract: reruns full version/upgrade/login, no redeploy and reconciles original failure only on success. GREEN: experience-preflight -> PASS; submit one bounded formal technical recheck same package, preserve all failed history and maintenance.

PROD_VERIFY_SUBMITTED: JOB-5f0ec9ba4b running official verify-prod, no deployment side effects. Prior turn progress was deployment and maintenance UI proof; current technical failure first occurrence, not a three-turn external blocker. Continue verified original recheck, maintain prod7 pause until public opening.

PROD_TECHNICAL_RECHECK_PASS: JOB5f0ec9ba4b succeeded, real UI login evidence724bytes/screenshot50813bytes generated. Original failed78497d264b retained, no deployment/migration rerun. GREEN: experience-preflight -> PASS; maintenance page7/print4 and official technical recheck complete, submit formal accept-prod for same package under existing authorization, then fresh public verification and original7 scheduler restoration.

PROD_ACCEPT_SUBMITTED: JOB-974b9f97d6 running; verified state original failed78497d264b now reconciledBy5f0ec9ba4b/supersededtrue and new technicalstatuspassed explicitly lists originaljob. Opening not yet complete; preserve scheduler7 paused pending public readiness.

PROD_OPEN_LIVE: accept974b9f97d6 now open-business; original maintenance OP-da9c28ead3bb36df4468/worker5881 running started04:39:30Z. before-backend-open scopeall9 PASS; public frontend still stopped, opening incomplete. Continue same monitor32810; original7 schedulers remain paused awaiting actual public-ready state.

PROD_PUBLIC_OPEN: OP-da9c28ead3bb36df4468 succeeded04:42:08Z, both candidate containers running; before-public-open all9 PASS. GREEN: experience-preflight -> PASS; real public8081 page/menu7/print4 smoke then restore original7 scheduler controls through UI, preserve observations. Formal accept job still awaited, no overall completion yet.

PROD_ACCEPT_SUCCESS: official974b9f97d6 succeeded04:43:47Z. Public menu7/print4 passed; all raw seven/five observations individually inspected (analytics2, predeclared context3, decorative external avatar2), only nonblocking events, reviewed with fresh raw hashes. GREEN: experience-preflight -> PASS; restore exact original production7 via real UI, preserving all previously paused controls.

READY_FOR_CLOSEOUT: prod original7 restored through real UI; seven observations individually reviewed nonblocking, all four scheduler checks PASS and live enabled7/fired0/runs empty/trx0. Production final-runtime PASS; new notification migration APPLIED, sourceBindingPendingfalse/readOnlyfalse/identityConflict0. Both env running same immutable package. GREEN: experience-preflight -> PASS; cleanup only owned C:/SpugHandoff/release/app-audit-20261202 fixed96c580273 via formal ownership/ancestry/hash cleanup; build092450 already deleted, stable executor66112 preserved. No source commits produced.

CLOSEOUT_VERIFIED_WAIT: owned cleanup session75250/Python26440 remains running, read_count13348->15926/read_bytes104314528->109376510 confirms ongoing ownership/file inspection; no cleanup proof yet, do not delete concurrently or claim closed. Stable executor66112/cwd verified. finalizer prepared privately but intentionally not run until cleanup receipt; task ready_for_closeout, overall goal active. Both servers are already open and original8/7 schedulers restored.

FINAL_AUDIT_PROGRESS: runtime/jobs/reconciliations/exact scheduler receipts/10 actual page-review evidence checks PASS. First auditor assertion expected intermediate5f0ec9ba4b link; current formal accept974b9f97d6 correctly replaces latest reconciledBy, with both technical proofs retaining original78497d264b in reconcilesJobIds. Auditor corrected to verify both actual successful proofs, no server/state mutation. Cleanup still live; no final PASS artifact until cleanup verified.

CLOSEOUT_PASS: original cleanup75250 exited0; app-audit-20261202 verified25583 tracked files, ownership/ancestry PASS, no new commits, gitRemovalExit0, registration/path absent. Build092450 also removed; stable executor66112 unchanged. finalize-current.py complete audit PASS jobs7/pageReviews10/worktreesRemoved2, outputs release-result.json/page-acceptance.json. Task completed after cleanup; final records commit staged only task6 files and owned shared-log sections, preserve all other workspace changes.

PUSH_PASS: exact owned records commit92fe51a pushed origin/int_main through7890, exit0. Final audit rerun PASS after commit (refreshes only verifiedAt in release-result); record timestamp refresh and successful push in final followup, no code/runtime changes. Shared working log byte hash preserved; no unrelated working changes staged.
