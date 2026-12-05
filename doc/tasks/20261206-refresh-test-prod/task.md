# 更新最新源码并发布测试及正式
## Current Status
completed — 同包021147/1cb7测试及正式发布、开放和验收通过；原调度全部恢复，本任务工作区已删除，slot11释放，稳定控制台未变；最终证据见release-result.md及final-release-proof.json。
## 目标与里程碑
1. 核验私密配置确定源码根目录、最新int_main、两服运行态及任务锁。
2. 保留开发区改动，更新源码，在本次新专用worktree验证和构建已提交内容。
3. 测试发布及真实页面验收通过，同包正式晋级、验收、恢复调度。
4. 记录运行证据，ready_for_closeout后清理本任务工作区与控制台，最终提交记录并completed。
## 预期验证
同一releaseTag的operation SUCCESS、manifest、env IMAGE_TAG、实际双镜像、backend UP、frontend HTTP200；迁移契约及真实页面验证通过。无审查服部署。
## 设计约束检查
- 是否引入 fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，正式发布机制及固定源码证据。
- 是否存在临时补丁或绕过：否。
## 经验门禁
- Trigger：最新代码测试发布及同包正式晋级。
- Preflight check：按experience-index读取server/login/release/checklist/worktree及PowerShell规则；核源码、脏文件保护、任务锁、迁移和恢复依据。
- Blocker：未知并发、无法验证的版本漂移、未登记迁移、测试失败、恢复条件或必要页面缺失。
- Verification：隔离验证、同包阶段回执及真实运行态；工作区归属、已合回提交和最终删除。
- Forbidden action：不混包、不改历史回执、不引入未提交源码、不操作59或NAS挂载、不删除其他任务资源。
- Evidence：execution-log.md和本轮脱敏摘要；私密原始回执不入Git。
## 必要发布登记修复
范围限将已有两份20261205索引迁移纳入release-sources.json的migrations；不改历史SQL或迁移台账。必须先以全量登记测试复现失败，补齐登记后测试通过，并在隔离MySQL验证两份真实迁移。修复提交合回int_main后按最终提交构建。

测试夹具最终方案：延长就绪期限的调查未解决问题，已撤回并保留失败记录。两份纯SQL/锁语义夹具的临时数据库使用有1GiB上限的tmpfs，保持原60/90轮真实健康门槛及全部业务断言，串行执行并清理自有容器；不测试崩溃恢复，也不改生产SQL。mysql012和mysql013全部原断言均已PASS，临时容器已清理；前端79项、后端475项及两份真实MySQL迁移验证通过；提交1cb7已推送并合回int_main。

## 里程碑结果
1. 最新源码核验及主工作区更新：PASS，原93项改动在快进时逐文件摘要保留。
2. 隔离构建验证及修复合回：PASS，最终提交1cb7，原构建清理故障经正式续办消除。
3. 同包两服发布与真实验收：PASS，调度恢复完成。
4. 清理与稳定控制台核验：PASS；本记录将单独选择性提交。
