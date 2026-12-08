# 执行记录

用户澄清：今天新增时区配置。只读比较仍保留的原后端容器与当前容器，Config仅Env增加DCC_WORKFLOW_ZONE_ID=Asia/Shanghai；HostConfig未变，挂载字段只是顺序变化，源与目标保持；原已停容器网络断开不能推断历史网络漂移。该配置来源已由用户解释，ERP事件属于独立变化，继续询问来源。
发布合同进一步核实：当前direct-three-server-v1把测试服同包技术验收schema作为正式expectedSchemaSha256；本包正式迁移APPLY为0。因此仅更新登记基线不能解决正式新增事件与测试结构不同的实质冲突，禁止用重登记、伪造测试schema或修改封存包绕过。保留事件且维持现有发布合同需要正式方案与明确边界，尚未执行任何相关变更。

GREEN: 正式调度恢复 -> 真实前端36项枚举，原七项5624/5623/5621/5620/5610/5609/5601逐项开启和状态读回PASS；5600保持原禁用。原回执changed与restored集合一致。恢复页7条观察逐项复核：0/1百度统计连接关闭；2/3/4事前拦截workbench/context POST及对应requestfailed/console；5/6外部头像HTTP502及对应console。全部保留，均不影响已通过的登录与调度操作，限此范围PASS_WITH_OBSERVATIONS，未修复外部资源。
只读漂移分析：登记prod schema为7ab89a23，今天任务初始及当前均95794bdb，ledger和镜像一致。当前test原始schema哈希严格匹配登记prod的7ab89a23，逐字段比对唯一差异为新增MySQL事件intruoyi_erp_plan166_enable_20261209_0500；表/列/索引/选项/触发器/存储过程均相同。事件创建2026-12-08 10:58:43，+08:00计划2026-12-09 05:00执行一次，PRESERVE且尚未执行，event_scheduler=ON；仅在计划2/租户166/05:00/cron/job5609等条件仍匹配时启用该ERP同步计划，条件不符回滚报错。注释称已授权但尚缺可信任务来源，已询问用户。
另外prod后端容器ID与登记不同，当前startedAt=2026-12-08T10:18:44.642915789Z，镜像保持旧版本，runtimeConfigSha也不同；该差异在本任务初始快照已存在，尚需核对重建与配置来源。未修改schema、事件、登记状态或正式程序。证据仅私密保存schema-drift-*.private.json、*-raw-schema.private.json、schema-diff.private.json和event-metadata.private.json。

BLOCKER: prod-preflight JOB-10152f0488 -> target-plan schemaSha256 与登记基线不同；未执行 promote-prod，正式仍旧版本。测试 mark-tested JOB-656d8fdebc 已成功，原八项调度已恢复。正式原七项调度已暂停，接续先通过真实 UI 恢复并只读比对 schema；禁止覆盖基线或继续部署。
GREEN: experience-preflight -> PASS；恢复仅限本任务暂停回执原七项 5624,5623,5621,5620,5610,5609,5601，逐项 UI 操作和状态读回；保留原禁用项5600。

BDD: 合并修复回归 -> Given 已提交上游业务修复和两项测试合同修复，When 在隔离工作区执行变更测试与授权回归，Then 正常/拒绝场景全部通过且无跳过。
GREEN: experience-preflight -> PASS；已读父任务门禁及对应经验文档，工作区无脏改动才更新固定提交。
实现提交已通过菜单迁移与分支运行端口钩子；没有绕过钩子。最终合并提交35a83ceba64528fa967a1bad10fc396153387783。

GREEN: experience-preflight -> PASS；登录基线与后续页面验收按真实页面路径执行，仅允许授权的调度暂停/恢复写入；读取最新登录和页面规则，保留每一条异常。必需范围为真实登录、排产工单数据、菜单分组、工艺路线、损失原因、操作日志与注册证流水、角色通用权限只读、签名设置、版本变更说明。

GREEN: experience-preflight -> PASS；最终目标35a83ceb在隔离工作区后端/前端/迁移全部通过，主工作区既有改动无重叠，允许快进融合。

REGRESSION: 合并目标35a83ceb -> 后端59类1177项、前端218项、965迁移历史检查全部PASS且无跳过；主线快进同提交，当前93项并发既有改动指纹未变化。
BLOCKER: JOB-10fcab93ee -> capture-saved-gxp-mode真实登录失败，尚无releaseTag、构建worktree或服务器写入。两服独立初次登录同样超时，保留失败原件。
GREEN: 登录恢复观察 -> 两服新浏览器真实登录通过；两条百度统计连接失败分别关联requestfailed/console，不影响本轮登录与菜单壳。发布器原有verify_login单独复验PASS，保存/运行GxP模式一致，无pending restart。未修改超时、凭据、网络策略或产品源码。初次加载原因未证实，不改写失败历史。
GREEN: experience-preflight -> PASS；原构建已终态且无tag/副作用，原登录门禁恢复后允许同提交独立重试；重试仍完整执行原登录与构建门禁。

BLOCKER: JOB-d1f61d882d / 2026-12-08-19-16-10 -> 菜单迁移检查120秒超时，无封存包、无部署/服务器写入。原失败保持，构建工作区保留归本任务收尾。
GREEN: 原菜单检查复验 -> 同目标、同打包SQL清单、同命令及120秒限制，56.234秒exit0；784项菜单/权限变化验证通过。未修改产品、检查逻辑或扩大超时。首次超时原因未知，不将其改写成功。
GREEN: experience-preflight -> PASS；旧任务终态且无封存包、无活动子进程后重派完整构建，新tag独立生成，不拼接旧失败产物。

GREEN: build-release JOB-2c2b0a007d -> SUCCESS；版本2026-12-08-19-27-35，提交35a83ceba64528fa967a1bad10fc396153387783，包SHA256 bb4331705a02129837619921c2472f9e9a3da8d18aea813c94eba8acd2896e34，manifest SHA256 8d1d8e2d5ade5f9fe0aff64e12fb9564918079848c348c4b7969c9b9b245d01f。1339项文件和10项数据库合同PASS，NAS原包存档，构建worktree全部25785受控文件核验且Git登记/物理目录已删除，无新提交。
GREEN: experience-preflight -> PASS；测试服172.30.30.58，实际登录基线已通过；仅通过真实前端暂停原启用定时任务、记录原列表和逐项回执，待排空核零后经正式publish-test流程停写、备份与部署。正式服待同包测试验收成功才晋级；两服原调度分别恢复。禁止跳过恢复点、复用失败tag或修改业务数据凑验收。

GREEN: test-preflight JOB-d3ace3d337 -> SUCCESS。真实前端枚举36项调度并暂停原启用8项（5624,5623,5621,5620,5610,5609,5601,5600），逐项状态读回PASS；drain触发/事务/启用均0且同步运行列表空。
页面观察逐项复核：事件0/1百度统计脚本连接关闭；2/3/4为事前只读规则拦截工作台个人上下文POST及其关联网络/console；5/6为外部头像图片HTTP502及关联console。当前真实登录、调度页36条完整枚举、8项状态修改与读回均通过；这些资源不参与调度控制，工作台初始化并非本次必需路径；图片/统计未修复，责任为外部资源，工作台POST拦截归验证边界。保留全部7条原件，评估人Codex，限调度控制范围PASS_WITH_OBSERVATIONS。

GREEN: publish-test JOB-4f4f0af6df -> SUCCESS；远端OP-9dc50f6fd5c72eba90de succeeded/worker stopped。独立核manifest、IMAGE_TAG、双镜像ID、UP、HTTP200、非维护及无pending全部PASS。数据库合同每阶段10项，after-migrations/before-backend-open/before-public-open齐全。
GREEN: test UI -> 九项真实页面检查PASS；本轮10条观察已在test-page-review-input.json逐条归因，结论PASS_WITH_OBSERVATIONS。排产/注册证列表实际返回空，不宣称有业务行或写入回归；操作日志真实20行、权限选择1387项、签名设置与版本变更说明已读。mark-tested JOB-656d8fdebc进行中。
GREEN: experience-preflight -> PASS；测试验收通过，恢复测试服原8项调度。后续正式服严格使用同tag/同双摘要，用户已明确授权正式发布，按既有external恢复责任合同执行；正式真实页面验收在受控入口，全部通过后accept-prod开放，再恢复正式原调度。

GREEN: experience-preflight -> PASS；两服同包运行/页面/数据库及原调度恢复通过、修复已融合；仅清理本任务明确列出的七份工作区，全部受控/ignored/消费者由正式清理器核验，pending沿原回执观察。

GREEN: experience-preflight -> PASS；两服同包运行/页面/数据库及原调度恢复通过、修复已融合；仅清理本任务明确列出的七份工作区，全部受控/ignored/消费者由正式清理器核验，pending沿原回执观察。

GREEN: experience-preflight -> PASS；两服同包运行/页面/数据库及原调度恢复通过、修复已融合；仅清理本任务明确列出的七份工作区，全部受控/ignored/消费者由正式清理器核验，pending沿原回执观察。

GREEN: experience-preflight -> PASS；两服同包运行/页面/数据库及原调度恢复通过、修复已融合；仅清理本任务明确列出的七份工作区，全部受控/ignored/消费者由正式清理器核验，pending沿原回执观察。

GREEN: experience-preflight -> PASS；两服同包运行/页面/数据库及原调度恢复通过、修复已融合；仅清理本任务明确列出的七份工作区，全部受控/ignored/消费者由正式清理器核验，pending沿原回执观察。
