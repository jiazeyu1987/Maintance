# 等待 IntRuoyi 更新并发布测试服（最新授权范围）
## Current Status
completed
最新提交 c3ddff142 已完成测试服发布：2026-11-30-01-34-36 / JOB-39f4522e11，运行态六项门禁、数据库契约、真实页面及打印认证通过，8项调度已恢复。全部本任务 worktree 已清理，执行器稳定路径已恢复。以下按日期保留历史过程，不覆盖本段最终结论。
## 目标
按最新用户指示，等待“更新 Git 代码”成功后同步 int_main 已提交源码，在专用临时 worktree 构建同一 releaseTag 并发布测试58、验收、恢复调度和收尾。本轮止于 publish-test；不执行 mark-tested、正式晋级或59部署，不扩展业务数据修补或删除范围。早期两服目标中的正式发布未在本轮执行，也不计作完成。
## 里程碑
1. 已完成：来源线程交付、独立同步并冻结 c3ddff142，测试起点和锁核验。
2. 已完成：专用隔离构建、同包续办、正式预检、测试发布、运行态及真实页面验收。
3. 已完成：打印助手认证、8项调度恢复、全部任务工作区删除及稳定执行器恢复；最终记录单独提交。
## 预期验证
operation=SUCCESS，manifest、IMAGE_TAG、实际双镜像一致，UP/200，迁移及三阶段数据库契约通过，真实登录/页面/版本说明/打印认证通过；观察逐项归因。
## 设计约束检查
- 是否引入 fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，使用正式发布契约与可恢复证据。
- 是否存在临时补丁或绕过：否。
## 经验门禁
- Trigger：Git同步、隔离构建、两服发布、页面验收、worktree清理。
- Preflight check：先读release-backup-restore、release-agent-checklist、server-access、login-access、worktree-memory和页面规则；核真实配置、锁、恢复资料、迁移登记及连续替代链；固定提交且排除脏文件；每次高风险动作前记录GREEN。
- Blocker：提交身份/配置未知、并发发布、迁移或契约失败、恢复依据不足、必要页面验收缺失；不以旧成功记录放行。
- Verification：同包运行态、真实页面、版本说明和打印认证，工作区归属与删除回执、执行器稳定路径。
- Forbidden action：不补业务数据、不重放历史SQL、不操作59或NAS删除、不夹带脏源码或其他任务文件、不伪造成功、不重复运行中的部署。
- Evidence：execution-log.md及私密任务证据；索引命中发布、worktree、PowerShell编码、页面验收、迁移契约。

## 本次工作区
- 维护实施：C:/SpugHandoff/release/sync-test-prod-20261128；01b4ef9起点，产生dfc5dfd已合入int_main，待最终清理。
- 安装验证：C:/SpugHandoff/release/network-install-20261128；固定dfc5dfd，无新提交，52项测试PASS；正式清理器核5443受控文件后删除成功，Git登记及物理目录均不存在。
- 应用构建工作区由build-release按新releaseTag创建；记录于实际job，禁止沿用上轮。
- 旧源码检查：C:/SpugHandoff/release/source-check-20261129，固定0f55fc9c5，无新提交；原迁移登记失败已由后继e34221cff隔离验证5项通过及成功构建解决。正式清理核25354受控文件，Git登记与物理目录均已删除；回执source-check-worktree-cleanup.json。

## 2026-11-29 阻塞与运行恢复
任务766仍在同步，01:12:51Z updated_count=1223303，事务1；多次观察未排空。未经停止并删除运行记录的授权，不强制终止。已通过真实前端恢复本任务暂停的原8项调度，enabled=8；原28项暂停状态不变。候选包和剩余维护worktree保留，未宣称发布完成。恢复调度后重新发布必须重新盘点和暂停调度，不可复用已恢复的暂停回执。

## 2026-11-29 用户续办授权
用户明确授权通过真实页面停止并删除测试服本次运行记录766，先保留审计证据，已同步业务数据保持。继续同一候选包测试与正式发布。执行前复核任务身份、活动状态、调度恢复状态和真实页面入口；不扩大到其他运行记录。

## 最新范围：等待代码更新后仅发布测试服
用户要求等待更新 Git 代码线程更新成功，再将最新已提交代码重新发布测试58；本轮不执行正式晋级或mark-tested。该线程已结束，代码同步edadb5832，本机迁移部分失败不直接推断远端失败。先独立核远端Git及测试目标预检，旧候选不再作为最新发布输入。

## 最新构建状态
2026-11-29-21-07-05 / JOB-f31c191c0b：migration-policy-and-history失败，7个新SQL未登记。更新Git代码已复现并修复中，另发现排产依赖误用.sql文件名；等待正式后继迁移/预检交付。本任务保持in_progress。测试58旧版本UP/200、maintenance=false；766已非活动状态（status30），保留原记录，未执行删除。

## 测试发布新阻断（2026-11-30）
候选21-58-55/f674c04已封存，原构建清理超时后通过JOB-d649ef0628完成同包NAS续办；工作区清理完成。目标预检JOB-989a97dd8f成功，发布JOB-5ece38ed92在路线快照PRECHECK失败，无deploy操作。扫描81条、更新0条、857项SOP_BINDING_MISSING全部来自已删除租户169/170/173/174，分别279/120/282/176项。已通知IntRuoyi核正式退租历史契约并修复；不补数据、不改不可变快照。本次8项调度已恢复，测试旧版本2026-11-27-17-47-06、UP/200、maintenance=false。等待来源修复，当前in_progress；尚未发布成功。

## 发布器前瞻迁移配套（待来源合同冻结）
已独立定位 reviewed_snapshot_migrations 固定拒绝后继，并且 snapshot_precheck 无条件运行旧全量 CLI。计划仅增加经审查、固定 ID/SHA/完整依赖链的新前瞻后继支持，旧包行为保留；新包依靠迁移目标预检与持续数据库契约，不能仅返回空检查冒充通过。等待来源线程交付后再按 RED/GREEN/REGRESSION 实施。
### 设计约束检查
- 是否引入 fallback/降级/吞异常：否。未知后继、缺失契约、旧迁移可执行均拒绝。
- 是否从根因和长期维护角度解决：是，统一已确认的历史保留及消费校验规则。
- 是否存在临时补丁或绕过：否，不按租户过滤，不补业务数据，不改历史 SQL。
### BDD
Given 具有固定后继及完整持续契约的新包，When 生成目标预检与执行计划，Then 旧全量回填不可执行，新结构和触发器合同必须验证；Given 旧包或未知后继，Then 旧验证保持或明确拒绝。

## 当前实际进度 2026-11-30
来源线程完成并推送 c3ddff14287a275898a01ae985e863930adc46f6，独立fetch确认HEAD及origin一致。维护前瞻迁移适配 c171565f9b7b7a69496159ce33a7110b54d4f357 已合入并推送int_main，79项回归及真实MySQL编排验证通过。稳定执行器已原子安装两文件，PID5108，配置和508条任务历史保持。新构建JOB-e286e137f5 / 2026-11-30-01-34-36 正在freeze-source，使用专用 C:/SpugHandoff/release/build/2026-11-30-01-34-36。维护worktree C:/SpugHandoff/release/snapshot-contract-20261130 产生c171565已融合且验证，待最终清理；旧维护worktree仍待清理。Current Status=in_progress；尚未发布成功，测试旧版本UP/200、maintenance=false。仅测试范围不变。

### 构建中验证补充
测试58的固定新迁移只读预检已真实返回PASS；不替代封存包正式预检。构建JOB-e286e137f5已通过迁移登记/历史门禁进入后端编译，实际Java42108运行于执行器5108子进程。旧维护worktree sync-test-prod-20261128 已通过5443文件校验删除（登记及物理均不存在）；新维护worktree的正式清理session64822进行中。未暂停测试调度、未停业务服务、未部署新包。

新维护worktree清理已完成：5445文件核验通过，Git登记与物理路径均已删除。仅新应用构建worktree仍在使用。

## Latest test deployment progress 2026-11-30 02:57 CST
Current Status=in_progress. Candidate2026-11-30-01-34-36/sourcec3ddff142: sealed original build cleanup resolved by JOB-6218278d39 SUCCEEDED; NAS verified. All owned maintenance and application build worktrees removed with formal receipts. Formal target prerequisites JOB-de932c5f01 SUCCEEDED. Real UI paused original8enabled jobs with independent receipt; fresh global drain fired0/runsEmpty/transactions0/enabled0. Test-only publish JOB-39f4522e11 running check-migration-plan; not yet deployment success. Remaining: migration/deploy/runtime/page verification, restore8jobs, final documentation/closeout. Original failed build retained; no business data supplementation or production promotion.

## Final closeout
2026-11-30：最新测试服范围 completed。运行态、真实页面、打印助手认证、调度恢复及工作区清理全部通过；证据见 release-verification.md。早期正式晋级未执行，不纳入本次成功结论。
