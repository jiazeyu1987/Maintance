# 执行记录

用户重新激活同一两服发布目标。前序任务已完成，先只读核对源码与实际运行版本；未提交新的发布操作。

前轮分类：只读确认旧版已完成，未推进新提交发布；当前继续完整新代码目标。远端 int_main=629e8a45ea13119dd6a986d44198ce1b2b239f6d，主工作区635472932落后3提交。差异新增两条20261201 SQL；既有脏文档和未跟踪报告不在本次变更路径，保持原状。正式最新观察065717/UP/200/非维护。

GREEN: experience-preflight -> PASS；已核迁移登记、worktree与UTF-8门禁。先同步主线，再创建本任务专用 C:/SpugHandoff/release/app-refresh-20261201 固定629e8a45提交。仅在专用worktree运行登记验证；正式构建仍走执行器的独立固定提交worktree。无新提交计划，失败保留证据，禁止遗漏SQL进入构建。

SOURCE_SYNC_PASS: 主线快进629e8a45，branch-runtime-port-guard通过；专用worktree完整检出25533文件，HEAD固定629e8a45。未修改应用代码、未产生新提交。
RED: Python312 -X utf8 -B -m unittest scripts.preflight.test_release_source_registration（专用worktree） -> FAIL，5项中1失败，准确缺少20261201_mes_active_order_pick_source.sql与20261201_mes_process_navigation_grouping.sql登记。其余4项通过。
BLOCKER: 新包构建等待应用侧登记及必要预检修复。按用户既有明确协调授权，已发送给“更新 Git 代码”01a20836-968a-7f72-82df-3b2ddb1b3837，要求验证提交推送且不执行服务器发布。工作区保留取证，本轮没有提交build/publish动作，旧两服065717继续运行。目标仍in_progress，非完成。

VERIFIED_WAIT: 前轮有实质进展（快进主线、独立工作区、确证登记失败并协调修复）。本轮wait_threads确认应用修复turn01a23094-9549-7e60-b707-e0cf91cb68d3仍active，最新文件修改已完成，正在补预检及契约；未将等待误判为终止。
PRECHECK: Docker Server29.9.1可用，nginx:1.27-alpine镜像sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10存在。固定worktree普通及ignored状态为空。已准备本任务private/refresh-test-prod-20261201独立helpers，尚无变更请求。
COMMAND_SCOPE_CORRECTION: 旧文档的原始全目录migration-policy命令误包含sourceReferences中的20261009_mes_edhr_source_creation_binding.sql而报缺metadata；该文件明确为保留来源，禁止独立执行，不是新应用故障。改用当前安装执行器实际intruoyi_build.migration_inputs（仍在固定worktree、Python -B）后准确失败SourceCatalogError，仅两条20261201新增SQL未登记；禁止改历史来源文件消除错误。

APPLICATION_FIX: 更新 Git 代码完成b60b6a1ce2870860d182cf4b40417ef6af4a5077并推送。7890代理fetch成功，主线及origin同SHA。应用记录11项本地MySQL测试、菜单检查和54个历史包校验通过。专用工作区在洁净无ignored状态下切换至新固定目标b60b6a1ce，未产生自有提交。
GREEN: 专用worktree Python -X utf8 -B -m unittest scripts.preflight.test_release_source_registration -> PASS 5/5；当前安装正式intruoyi_build.migration_inputs(Path.cwd()) -> PASS，工作区git status空。
GREEN: experience-preflight -> PASS；构建使用已提交b60b6a1ce，独立执行器自动创建本轮tag工作区，不含主线脏数据；本地状态无queued/running发布任务。提交唯一requestId refresh-test-prod-20261201-b60b6a1ce-build，后续核原job/进程，不重复构建。两服部署和真实验收仍待完成。

BUILD_STARTED: 唯一build-release JOB-332753ba0f accepted。08:24:54Z实际运行releaseTag=2026-12-01-16-23-25，freeze-source；稳定执行器66112活跃，Git子进程66012/64560/26628活跃（26628 CPU3.296875）。来源合同/空间/NAS认证已通过，自动构建worktree C:/SpugHandoff/release/build/2026-12-01-16-23-25固定b60b6a1ce。本轮尚未部署两服，继续等待同一job，不能以旧065717发布完成代替新目标。

VERIFIED_WAIT: 前轮推进修复确认与新构建；当前同一JOB-332753ba0f已通过freeze-source/migration-policy-and-history，阶段compile-backend。08:39:05Z执行器66112及Java16652实际活跃，JavaCPU从50.6875增至325.78125s。已观察12个模块JAR、MES target生成和Java读1354842721/写152042060bytes（中间采样）。没有新错误或重复任务，候选包封存、测试/正式部署、页面验收和工作区收尾仍未完成。保留原job持续观察，不因等待创建新任务。

BUILD_PROGRESS: 后端编译及前端依赖恢复通过，08:50:12Z compile-frontend，Node29312 CPU135.375s、esbuild61292 CPU6.828125s。尚未封包或部署。
NEW_BLOCKER_CONFIRMED: 页面验收条件审查发现本次新菜单SQL及preflight错误要求生产放行path=/mes/pro/production-release/pqc。两服分别真实只读查询确认现值均id605071315,parent991516,path=/mes/production-release/pqc,component=mes/pro/production-release/PqcProductionReleasePage,sort50；与20260831及20261026正式历史迁移一致。应用本地fixture使用错误路径，故静态/隔离测试通过未能验证真实起点。已通知更新 Git 代码修正尚未执行新SQL、preflight与基线测试，禁止改服务器凑通过。原查询证据保存在本任务private/menu-origin-query.json和menu-prod-query.json。
GREEN: experience-preflight -> PASS；已明确该候选无法通过真实目标迁移，按快速失败要求停止本任务自有前端编译进程。停止前必须同查原job仍compile-frontend、Node29312的cwd精确属于本tag工作区且祖先为稳定执行器66112，保存进程归属；仅终止该Node及其esbuild子进程，保留执行器、原失败历史、工作区和所有其他任务。不得复用错误包进入部署。

STOP_ATTEMPT_NO_MUTATION: SQLite观测读取较慢，停止脚本取得记录后发现Node29312已不存在，归属前置校验以NoSuchProcess退出，未生成停止回执且未发出任何terminate。独立核Node29312/esbuild61292均已消失，执行器66112活跃；08:59:23Z数据库job仍记录compile-frontend/running，等待原任务最终状态，不能宣称人工已停止或重派。候选仍因菜单路径错误禁止晋级。

GREEN: experience-preflight -> PASS；原job已推进build-complete-images，09:03实查Docker54692及其buildx51864均祖先66112，命令精确指向state/packages/2026-12-01-16-23-25/build-context/Dockerfile.backend和intruoyi-backend:同tag。仅停止该已确认无发布价值的自有构建客户端及其子进程，保存归属证据，让执行器记录真实失败；不终止Docker服务、执行器或其他任务。

ABANDONED_CANDIDATE: build-image-stop-proof.json确认仅停止51864/54692，执行器保留；原JOB-332753ba0f真实FAILED docker build exit15，无封包/服务器部署。正式resolve-task JOB-c5e11a7093 SUCCEEDED，原失败保留并abandon，错误tag162325不得复用。
FIX_AND_REAL_TARGET_PASS: 应用修复5c58315696cb87e60ed23f41a4f7ef55bca91fc3已推送，7890fetch核main/origin同SHA；专用预检worktree洁净切换此固定提交。5项登记测试和实际migration_inputs通过。应用4项回归重放六份历史迁移并拒绝错误路径；本任务进一步从固定提交提取两份preflight，经正式validate只读校验，分别在真实test58/prod57运行；四个结果全部TARGET_PREFLIGHT_PASS，证据private/prebuild-5c5831569-test.json及prod.json。只读预检不是迁移已执行；正式随包部署时仍重验。
GREEN: experience-preflight -> PASS；原错误构建已终态abandon，实际执行器无构建子进程，修正提交真实两服前置条件已确认。使用唯一refresh-test-prod-20261201-5c5831569-build请求重新构建新不可变tag，禁止使用旧162325包/输出。所有服务器写入仍未开始。

NEW_BUILD_STARTED: JOB-0ee39a2e86 accepted，09:22:46Z实际running/check-committed-release-contract，稳定执行器66112活跃。目标5c5831569，新tag尚未分配。后续仅跟踪此原job；旧JOB-332753ba0f/tag162325作废。修正后包构建、两服发布及最终清理仍待完成，不可声称目标已完成。

VERIFIED_WAIT: 修正构建JOB-0ee39a2e86已分配2026-12-01-17-24-36，自动工作区C:/SpugHandoff/release/build/2026-12-01-17-24-36，固定5c5831569。09:28:46Z实际freeze-source，Git73460活跃CPU1.53125->3.59375；执行器66112保留，未重复任务。新tag专属precheck/publish/promote参数已准备但未提交。旧未发送的162325参数禁止使用；无新服务器写入。

VERIFIED_BUILD_PROGRESS: 09:34:12Z原JOB-0ee39a2e86已完成freeze-source及migration-policy-and-history，进入compile-backend，实际Java64484和cmd56012由稳定执行器66112持有。未出现错误；前端、镜像封存、两服发布/验收/收尾仍未完成。继续原job，不重新构建。

VERIFIED_BUILD_PROGRESS: 同一JOB-0ee39a2e86/tag172436后端编译与前端依赖恢复均完成。09:54:38Z实际compile-frontend，Node75452 CPU71.5625s（先前0.89），esbuild64700 CPU2.359375s，稳定执行器66112活跃；无新错误。两服未暂停调度/停服/迁移。包封存、同包两服运行态/页面/菜单/打印及收尾仍待完成。

VERIFIED_BUILD_PROGRESS: tag172436前端编译已完成，10:07:39Z原JOB-0ee39a2e86处于build-complete-images；执行器66112和Docker63572/buildx36812实际活跃。只读docker images已观察该tag后端e7941b817136/677MB，前端尚待完成。原Docker25640自然退出后采用当前实际子进程核对，无重启/重复构建。完整镜像内身份、后端合同、封包/NAS和服务器发布仍未完成。

PACKAGE_SEALED: 同一JOB-0ee39a2e86双镜像、镜像内版本及后端产物合同均通过。tag172436/git5c5831569封存manifestSHA12e7958672ffd73db7f57233f035bb15e223bea4f64a1d589da913f80864c1c4/packageSHA911b9ff2e25315edfe446a72c63d3ba639e58b3ec874badd6a061cf83d50fbad，证据build-seal-proof.json。阶段publish-original-package-to-nas包含正式cleanup_sealed_build前置，cleanup回执尚未形成，故不能宣称NAS/构建成功或部署。仅收尾失败时按同一原包正式续办，不重新编译。

BUILD_CLOSEOUT_FAILED: 10:26:08Z原JOB-0ee39a2e86终态FAILED，仅git worktree remove --force自身工作区超180s。此前受控文件归属核验与封包均完成；稳定执行器66112正常、无Git构建子进程。未部署两服。
GREEN: experience-preflight -> PASS；按现有nas_package_retry正式续办原封存包，固定原job/tag/commit/摘要及外置清理归属证明，完成清理和NAS上传而不重编译，不修改失败历史或直接删除未知文件。唯一requestId refresh-20261201-172436-resume-sealed。

RETRY_INPUT_CORRECTION: 首次续办JOB-e1cba0dd02因请求缺少顶层releaseTag被Retry release tag mismatch拒绝，尚未进入任何步骤/副作用。保留失败；新请求显式绑定releaseTag172436与原JOB-0ee39a2e86，唯一requestId增加-bound。此为维护请求参数错误，不是原包或应用失败；禁止改原记录凑成功。

BUILD_RESUME_SUCCESS: JOB-110c509364于10:37:40Z终态SUCCEEDED，原包逐成员和摘要验证通过，原工作区正式清理及NAS原包上传完成。保持tag172436/git5c5831569/packageSHA911b9ff2.../manifestSHA12e79586...，未重编译或部署服务器。
GREEN: experience-preflight -> PASS；使用precheck-test-172436.json对同一原包执行check-prerequisites，先核目标真实版本/迁移计划/恢复依据再停调度。此前两条新迁移真实只读预检已通过，但本阶段仍要求随包完整检查。

AUTHORIZATION_RECONFIRMED: 用户再次确认同包晋级正式服。回复关联旧2026-11-30确认框，当前活动两服更新目标已进入新包2026-12-01-17-24-36预检；已告知按当前目标先验收新包再同包晋级，不将旧包回退部署。尚无新服务器写入。

TEST_PRECHECK_PASS: JOB-76097eb4a4 succeeded，目标起点、迁移计划和升级路径通过；NAS原包目录存在于正式包记录，摘要保持。
GREEN: experience-preflight -> PASS；进入测试58真实页面调度暂停，记录本轮原启用清单，仅暂停当前启用项，排空后发布同包172436，验收后按原回执恢复。

TEST_QUIESCED: 真实页面登录、36任务全量盘点及8项原启用任务暂停通过；回执scheduler-test-refresh-20261201.private.json。7观察逐项核验：百度统计连接失败及console两项；预声明只读工作台context POST拦截及其失败/console三项；外部头像502及console两项。均非调度操作必要依赖，实际授权请求返回成功且状态读回一致，判PASS_WITH_OBSERVATIONS，不宣称无异常。10:46:29Z实时fired=0、ERP active为空、transactions=0、enabled=0。
GREEN: experience-preflight -> PASS；提交唯一publish-test-172436请求，执行器负责恢复检查点、固定迁移和镜像切换；保留失败并核原操作，不重复派发。

TEST_DEPLOY_PROGRESS: 原OP-9e7f35c655e4eeebbf0c worker6182持续推进。恢复检查点SQL7986636727bytes、Redis4853760bytes、MinIO9685125120bytes及完整record335136bytes已生成。after-migrations和prospective-readiness全部8项数据库合同PASS，含mes-active-order-pick-source。候选backend已running，frontend候选尚未运行；不能宣称页面验收或发布成功。

TEST_REMOTE_SUCCESS: OP-9e7f35c655e4eeebbf0c succeeded 11:22:48Z，worker stopped，backend/frontend均运行候选镜像。启动日志Started=true、无异常/OOM/restart。先前公共48081拒连仅记录为当时未就绪；实际发布结论仍以登记网络observe及终态为准。
GREEN: experience-preflight -> PASS；开始测试58真实公开页面验收，固定172436/5c5831569；真实登录、排产列表、工序/损耗菜单层级导航、版本说明、打印助手ticket及iframe。保留所有异常，逐项归因；不把冒烟当完整业务E2E或物理打印。

TEST_PAGE_ACCEPTANCE: 当前172436/完整5c5831569真实公开登录、排产既有空列表(code0)、工艺流程parent991514且route/craft/process顺序、损耗原因parent991516且位于真实生产放行路径后，均经实际菜单点击PASS；页面版本和非空变更说明PASS。打印助手58:18733真实ticket及认证iframe绑定同版本PASS。逐项核菜单5事件（外部统计2、预声明非必需workbench拦截3），打印7事件另有外部头像502+console2；所有必要路径/接口通过，无业务错误或pageerror，判PASS_WITH_OBSERVATIONS，未修外部资源，不作为全业务E2E/物理打印。新observe UP/200、maintenance=false、openingPending=false，.env IMAGE_TAG172436。待官方job终态和镜像身份最终核验。

GREEN: experience-preflight -> PASS；测试JOB-420f68f7e5于11:28:53Z观察终态SUCCEEDED。实际页面及打印验收已通过，按本轮原回执恢复8项测试调度，原暂停任务保持；随后同包正式预检及晋级，不操作59。

TEST_RELEASE_PASS: final-runtime.py PASS，绑定JOB-420f68f7e5/172436/5c5831569/manifest12e79586/package911b9ff2/.env/实际backend37f1ac89、frontend1181d638/UP/200/非维护/technical passed。正式执行器已将包stage置tested，不重复mark-tested。真实页面精确恢复原8调度，7观察逐项为统计2、非必需工作台拦截3、外部头像502+console2，必要登录/36项盘点/状态变更读回通过，PASS_WITH_OBSERVATIONS。
GREEN: experience-preflight -> PASS；提交同包正式预检check-prerequisites，正式服未暂停或切换，遵循已批准外部恢复策略，不冒称新增正式全量备份。

PROD_PRECHECK_PASS: JOB-a4641fb26e终态SUCCEEDED，正式起点/空间资源/迁移计划及已验证升级路径通过，固定测试已验同包172436。
GREEN: experience-preflight -> PASS；通过正式57真实前端盘点当前全部调度，仅暂停本次原启用项并持久回执，排空后提交一次promote-prod；用户同包正式授权有效。

PROD_SCHEDULERS_PAUSED: 真实页面36项盘点，精确暂停原7项5624/5623/5621/5620/5610/5609/5601。7观察逐项核为统计2、预声明非必要工作台拦截3、外部头像502/console2；必要登录/页面/状态写入读回PASS，判PASS_WITH_OBSERVATIONS。11:38:49Z排空尚未完成：fired1、活动ERP同步8436/status10/updated288、transactions1、enabled0；等待该既有任务自然结束，不提交晋级、不擅自取消/删除当前运行记录。

PROD_DRAIN_WAIT: 只读DESCRIBE后核当前8436为STOCK，同类历史三轮约20至24分钟、约1.3万更新且部分失败；当前仍运行并递增，不能用历史时长承诺完成时间，亦不能把历史status30当本轮成功。等待期间不提交正式晋级。
GREEN: experience-preflight -> PASS；独立清理本任务已终态abandon的错误候选162325工作区，仅该绝对目录，目标b60b6a1ce已包含于int_main；正式cleanup_build_worktree核tracked全部字节、已知构建产物归属、无消费者并先外存证明。保留未知文件/失败证据，不触碰当前包、其他工作区或稳定执行器。

CLEANUP_TIMEOUT_RECONCILIATION: 已作废162325工作区完整归属校验通过并外存proof后，git remove180s超时。随后只读确认目标物理目录已不存在、无匹配该路径的Git进程；保留原超时，使用同一正式清理函数及同一外置归属proof复核Git登记并收口，禁止重建/泛删目录。

PROD_DRAIN_COMPLETE: 原8436为测试A/166库存同步，status30自然结束后整轮继续生产工单8440；只读核同类历史约13分钟，未擅自终止/删除/更改租户数据。12:08:26Z实时fired0、active runs空、transactions0、enabled0，整轮已自然排空。额外只读ERP页面检查不作为新版验收，直接导航引起4项response-read采样缺口保留，不宣称该检查完整通过；admin页面未显示跨租户运行，未操作8436/8440。
ABANDONED_WORKTREE_CLOSED: 同一正式清理器凭原proof续核162325，registeredAfter=false、physicalPathExists=false、producedNewCommits=false、目标已在int_main。原180s超时保留。
GREEN: experience-preflight -> PASS；正式预检成功、测试同包验收、原调度暂停回执及当前零排空已齐，提交一次promote-prod172436，按原外部恢复责任策略执行，保持维护待真实页面验收后开放。

GREEN: experience-preflight -> PASS；当前包已封存并完成测试验收，正式晋级仅消费固定原包。本任务app-refresh-20261201预检工作区无后续用途，按既有正式清理器核固定5c5831569/主线包含关系/全文件归属/无消费者，外存证明后删除；未知改动即保留阻塞，不触碰主工作区或其他任务。任务总体仍in_progress，正式验收未完成。

PROD_REMOTE_SUCCESS: OP-0f1a3f3f0c94cb7fad35 succeeded12:23:19Z、worker stopped、候选backend running，正常frontend stopped符合维护状态。after-migrations及prospective-readiness全部8合同PASS；采用已确认外部恢复策略，recoveryFiles为空不冒称新增正式全量备份。
GREEN: experience-preflight -> PASS；在正式维护验收入口57:38084执行真实登录/排产/新菜单层级及真实导航/版本说明/打印助手ticket+认证iframe，绑定同包172436/5c5831569；必要检查及逐项异常评审通过后，待官方job终态再accept-prod。

PROD_MAINTENANCE_ACCEPTANCE: 真实57:38084全部5项菜单/版本检查及4项打印认证检查PASS，同包172436/5c5831569。菜单5和打印5观察逐项为百度统计连接失败及console2、预声明非必需工作台context POST拦截及关联失败/console3；所有必要页面/接口成功且无业务错误/pageerror，PASS_WITH_OBSERVATIONS，外部观察保留未修。JOB-c68456cc20于12:29:39Z核终态SUCCEEDED、技术登录完成。
WORKTREE_CLOSED: app-refresh-20261201完整25541受控文件核验，git remove exit0，Git登记和物理目录均无，未产生新提交，5c已在int_main。
GREEN: experience-preflight -> PASS；依据同包真实维护验收和原正式授权执行accept-prod，随后必须重新核公开入口/页面/打印/镜像及来源绑定，并恢复原7调度；尚不宣称正式开放完成。

PROD_OPEN_REMOTE_SUCCESS: OP-5102676c1b5298609728 succeeded12:39:42Z、worker stopped，前后端均running候选镜像，before-backend-open全部8合同PASS。尚待官方accept job终态及公开页面复核。
GREEN: experience-preflight -> PASS；正式公开57:8081真实登录/排产/菜单重组导航/版本说明/打印认证复验，仍绑定172436/5c5831569并保留全部事件。

PROD_PUBLIC_ACCEPTANCE: 正式57:8081全部真实登录/排产既有空列表/工艺流程和损耗导航层级/172436版本与5c提交及变更说明PASS；57:18733打印ticket及iframe认证PASS。菜单5、打印5事件均逐项归因统计2与预声明非必需context拦截3，必要动作全通过，无业务错误/pageerror，PASS_WITH_OBSERVATIONS。新observe UP/200/非维护/openingPending=false，.env IMAGE_TAG172436；JOB-339b42596b已终态SUCCEEDED。
GREEN: experience-preflight -> PASS；按scheduler-prod-refresh-20261201.private.json精确恢复原7项正式调度，原暂停项保持。之后独立镜像/来源绑定及两服运行态和收尾核验。

READY_FOR_CLOSEOUT: 正式原7调度真实页面恢复通过，7事件逐项评审为统计2/只读工作台拦截3/外部头像502及console2，必要登录/36项盘点/状态写入读回均PASS，PASS_WITH_OBSERVATIONS。两服独立运行态PASS、同包172436/5c5831569，实际镜像ID一致；正式开放JOB-339b42596b成功。两服backupSourceBindingPending=false、runtimeOpeningPending=false、readOnly两项false；schemaSha256相同1e0a8d8f...，环境迁移台账摘要各自验证不强行要求相同。所有3个任务自有工作区Git登记已无，物理目录已无，无自有新提交；稳定执行器66112创建时间和source/cwd保持。状态ready_for_closeout，待最终证据与记录提交。

CLOSEOUT_PASS: finalize-evidence.py重新断言6个成功任务、两服完整运行态、来源绑定、原调度精确恢复、10轮已逐项审查页面、3个自有工作区无登记/物理路径及稳定执行器；输出release-result.json与page-acceptance.json。主线/origin均5c5831569，维护主线/origin33b78c4。无自有新代码提交需要融合。任务completed，待只提交本任务最终记录并推送，所有其他脏改动保持。
