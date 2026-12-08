# 候选 a1f3084c9 发布阻断

本轮尚未构建、停服或部署。当前候选及原失败日志保持；仅发布验收，未自动修改业务代码或弱化测试。

## 已完成
- 经指定代理再次fetch，origin/int_main仍为a1f3084c909b9da07714b79c53cd37b49d7b7e95。
- 前端203项通过；965项迁移、历史摘要与源码登记通过，两服无新增待执行迁移。
- 48个变更后端测试类均有报告，3类共14项error。
- 文件访问补充回归：BusinessFileAccessServiceTest共10项，7项failure。
- DCC补充回归7类96项，88项通过，DccControlledFilePreviewProtectionTest有6项failure、2项error。

## 必须解决的失败
1. **完工审计写读合同不一致（业务代码）**：MesTeamLeaderActiveOrderCompletionServiceImpl.appendCompletionGxpAudit写入confirmIncompleteProgress、productionProgressPercent、inspectionProgressPercent，而MesEdhrSourceCreationVerificationService.requireCompletionCreation第94行仍使用不含这些字段的精确keys集合。MesCompletionAggregationAuditTransactionTest两条正常完工路径抛SOURCE_OWNER_INTEGRITY_FAILED。当前源码证明不匹配；未声称该问题由本轮两个新提交引入。修复需要明确新旧审计协议及字段完整性验证，不能简单关闭审计或忽略未知字段。
2. **真实Spring测试依赖缺失**：MesCompletionSourceProducerPersistenceTest的@Import没有MesPackagingLeaderAccess，完成进度服务新增依赖导致上下文加载失败，11项error。应接入真实依赖及必要数据，不能用空实现通过。
3. **签名测试快照不完整**：MesP0TeamLeaderReviewSignatureServiceTest成功场景的工序快照缺少生产数量，MesProductionQuantityRange.of拒绝，1项error。保持数量校验，补齐符合业务合同的测试快照。
4. **文件访问测试仍配置旧调用入口**：BusinessFileAccessService已调用provider.resolve(request)，BusinessFileAccessServiceTest多处只配置resolve(fileId)，Mockito默认返回空结果导致7项failure。应覆盖新请求上下文及拒绝路径，不能将这7项直接标记通过。
5. **受控预览测试缺少授权守卫**：DccControlledFilePreviewProtectionTest未注入detailAuthorizationGuard，8项均因NullPointerException失败；需要完整授权上下文与拒绝分支验证，不能跳过守卫。

## 服务器和后续
2026-12-08T07:05:28Z只读复查：无活动/未解决中断发布任务；测试服、正式服仍2026-12-07-22-02-52，后端UP、前端200、非维护，开放/来源绑定均无pending。该状态只证明旧版本正常，不是本次目标成功。

原始日志在本机受保护任务目录，脱敏结果为backend-result.json、frontend-result.json、file-access-result.json、file-access-dcc-result.json、blocked-runtime-observation.json。
修复提交后重新固定候选，在专属worktree验证失败类别及受影响回归，再按同一新releaseTag构建→测试发布验收→正式晋级验收。现有worktree因验证失败保留，不清理、不提交失败实现。
