# 测试服发布结论

2026-12-04：完成仅测试服发布及本任务收尾。

- 源码：e72db17db409b32230987c178be703f882dff845，已融合 int_main。
- 发布包：2026-12-04-10-07-17；JOB-be3e496799 succeeded；OP-2426bed5e1bfa89df6fa succeeded。
- 独立运行态：operation SUCCESS、manifest/IMAGE_TAG/实际双镜像一致、backend UP、frontend 200、维护关闭、无开放 pending。私密原始回执位于 C:/SpugHandoff/release/private/latest-test-prod-20261204/repaired-e72db17d/test-final-runtime-verification.json。
- 封存包 1336 文件核验 PASS；三个必需数据库契约阶段均为 scope=all、10项 PASS，见 repaired-e72db17d/database-contract-receipts.json。
- 真实页面9项必需检查 PASS：登录、排程订单、工艺组、损失原因组、操作日志、证书审核、租户公共权限、签名凭据设置、版本和变更说明。
- 页面审定 PASS_WITH_OBSERVATIONS：统计脚本连接失败2次、外部头像502两次、只读边界拦截工作台POST三次及签名初始化POST三次。均保留原始证据；未宣称工作台写入或签名初始化成功。订单与审核列表为空，不代表有数据的完整业务流程已验收。
- 原8个调度任务经真实页面精确恢复；恢复后运行态正常。
- app-latest-1204 与 mt-latest-1204 清理均 PASS，Git登记和物理目录均已移除；slot10释放且其他登记保持不变。两份清理proof与slot-closeout.json在 repaired-e72db17d。
- 稳定执行器 PID68024、创建时间1796215283.485823、工作目录 C:/SpugHandoff/release/source/ops/spug/release-center 保持不变。

本轮不执行 mark-tested、promote-prod、promote-backup。初次构建在封存后清理超时，正式续办 JOB-50d4abab12 成功；保留原失败历史，未以不同包替换。
