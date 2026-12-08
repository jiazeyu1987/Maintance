# 最新 IntRuoyi 测试服发布及正式服晋级

## Current Status
completed — 同包2026-12-08-19-27-35已在测试服和正式服发布、验收并开放。双镜像、manifest、IMAGE_TAG、UP/200、真实页面和原调度恢复全部通过；Asia/Shanghai与12月9日05:00 ERP事件保持。自有七份遗留工作区和成功构建工作区均已删除、Git登记已移除；端口槽11释放，执行器稳定入口及源码身份核验PASS。最终发布和收尾证据见attempt-35a83ceb/final-release-evidence.json及closeout-verification.json。

## 目标与范围
获取当前远端最新 IntRuoyi 已提交代码，在本次专属临时 worktree 验证并构建单一 releaseTag；测试服真实验收成功后，同包晋级正式服并验收。范围止于测试及正式服。前序并行构建任务与20261207-evening-test-prod均已completed，旧成功不代表本次最新代码已发布。

## 里程碑与预期验证
1. 核当前源码路径/远端提交、执行器版本、活动任务、两服实际版本和恢复依据。
2. 专属隔离worktree固定提交；执行变更相关测试、迁移/数据库合同、容量及构建门禁。
3. 同包发布测试服，核operation SUCCESS、manifest、IMAGE_TAG、双镜像、backend UP、frontend 200、真实登录页面/版本/变更说明。
4. 同包mark-tested后晋级正式服，完成相同技术及真实页面验收、原调度恢复。
5. ready_for_closeout后记录结论、清理本任务worktree及恢复稳定控制台，最终completed并提交自有记录。

## 当前证据
最终候选35a83ceba64528fa967a1bad10fc396153387783已在app-repaired-1208隔离验证；app-latest-1208保留已合并修复分支；mt-latest-1208、mt-repaired-1208固定维护f064d37b。两服起点仍2026-12-07-22-02-52、UP/200且非维护；965项迁移历史检查PASS，两服新增APPLY均0。主线融合保留当时93项并发既有修改的指纹。最终证据在attempt-35a83ceb；旧失败证据不覆盖。当前构建由执行器新建本次tag专属worktree，输入仅目标提交。

## 设计约束检查
- 是否引入fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，沿用固定包及正式发布恢复合同。
- 是否存在临时补丁或绕过：否。

## 修复范围与验证
用户追加“先提交修复的内容”。修复完工审计协议写读一致性、真实依赖注册及变更后测试数据/调用合同。保持严格字段、来源、授权和数量检查，禁止通过吞异常、去掉断言或放宽权限消除失败。先用现有失败报告作为RED，再验证正常和篡改拒绝路径，执行相关回归；只提交本任务文件。现有隔离app-latest-1208转为修复分支，完成后固定新提交并另建发布工作区，不把未提交修改打包。

## 经验门禁
- Trigger：用户激活最新代码测试到正式发布目标。
- Preflight check：按索引读取release-backup-restore、release-agent-checklist、server-access、login-access、worktree-memory；安装并行实现须核依赖闭包、私密资源预算和稳定入口，不仅凭主线源码判断运行版本。先查实际活动任务/原失败和恢复责任。
- Blocker：同环境活动任务、未知远端版本或恢复依据、迁移/源码合同失败、容量不足、真实页面失败、工作区归属或进程身份不明。
- Verification：同一提交/releaseTag的全过程证据，真实前端路径、双镜像/健康/环境标签，合并及清理双核，最终稳定运行路径。
- Forbidden action：不重派活动任务、不拼接旧发布结果、不纳入脏源码、不覆盖旧包/历史或私密凭据、不扩大到审查服、不动共享NAS挂载或他人工作区。
- Evidence：execution-log.md、固定提交与脱敏回执；凭据仅读取受保护配置，不输出原始敏感状态。

## 最终验证与收尾（2026-12-09）
应用固定35a83ceba64528fa967a1bad10fc396153387783（上游589e9918及两项测试修复），隔离后端1177项、前端218项、迁移965项通过。维护修复主线e4f5acd7、稳定安装af5664b9，两树186项回归0skip；全部实现提交已融合。
同包2026-12-08-19-27-35：build JOB-2c2b0a007d、publish-test JOB-4f4f0af6df、mark-tested JOB-656d8fdebc、promote-prod JOB-b85dd87d67、accept-prod JOB-fc0bed1e7b均成功。正式OP-6c618f9887ec44f7aa4e SUCCESS且worker stopped。包SHA bb4331705a02129837619921c2472f9e9a3da8d18aea813c94eba8acd2896e34，manifest SHA 8d1d8e2d5ade5f9fe0aff64e12fb9564918079848c348c4b7969c9b9b245d01f。
两服manifest/IMAGE_TAG/双镜像/UP/HTTP200/非维护/无pending独立复核PASS；数据库合同每阶段10项；各9项真实只读页面检查PASS，外部资源和只读边界观察逐条保留。排产和证书列表实际为空，验收不覆盖业务行写入或签名初始化。
原调度测试8项、正式7项真实前端逐项恢复。正式Asia/Shanghai与intruoyi_erp_plan166_enable_20261209_0500完整元数据保持，计划未提前执行，05:00自动启用仍由原事件负责。
工作区精确清理：app-latest-1208、app-repaired-1208、mt-latest-1208、mt-repaired-1208、mt-operational-events-1208、mt-events-install-1208、失败构建build/2026-12-08-19-16-10均已删除且Git无登记；成功构建build/2026-12-08-19-27-35亦已删除。新提交均合入对应int_main并在合并树验证；生成物由正式清理器核验，旧失败保留。端口槽11已释放，未启动本地业务进程。稳定执行器PID62800/createTime1796745722.7551324，cwd=C:/SpugHandoff/release/source/ops/spug/release-center，18112监听及实际源码摘要PASS。
本任务范围止于测试和正式服，未发布备用服；正式恢复沿既有external合同，不声称本轮重新制作全量备份。新并行构建功能没有随本次修复安装，不以本轮发布推断其已启用或提速。
