# 修复候选 b711b76a 发布续办

## Current Status
completed — 最新int_main提交b711b76a已封存为2026-12-07-22-02-52，测试服验收后同包晋级正式服并开放。两服运行身份、数据库合同、真实只读页面及原调度恢复通过；本任务六份验证工作区和构建工作区均已核验删除，无新提交、无需合回。稳定执行器身份与路径核验通过，本机8081未停止或修改，旧失败证据保留。

## 目标与里程碑
1. 将应用int_main安全快进至固定候选，保持原有未提交改动；新建app-validated-1207和mt-validated-1207。
2. 验证6个修复文件及发布变更相关前后端回归、迁移合同和两服运行起点。
3. 同一releaseTag构建、发布测试服、真实页面验收、mark-tested、晋级正式及恢复调度。
4. ready_for_closeout后核来源、清理本任务全部旧/新工作区及控制台路径，最终完成。原目标、授权和完整验收合同继承父任务。

## 预期验证
前端64文件及后端33类变更相关回归实际通过，不以旧候选或提交说明替代；同包清单/摘要、operation SUCCESS、远端IMAGE_TAG、真实双镜像、UP/HTTP200、页面版本/变更说明、原调度和最终清理均需证据。

## 设计约束检查
- 是否引入fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是；固定正式修复提交再验证，不修改生产行为凑通过。
- 是否存在临时补丁或绕过：否。

## 经验门禁
- Trigger：用户通知上游已修复后恢复发布。
- Preflight check：当前int_main/远端SHA、脏改动边界、仅提交输入；新建专属完整worktree；沿用已读PowerShell、worktree及发布/备份门禁；浏览器官方v1223已装好，使用独立node_modules/target。
- Blocker：快进冲突、未知改动、回归失败、来源/目标状态漂移、锁与恢复依据不明、未知消费者或未融合提交。
- Verification：逐候选独立日志，前后端实际测试；远端起点与发布闭环、所有6份自有工作区收尾和控制台稳定路径。
- Forbidden action：不覆盖用户改动，不复用旧发布worktree，不混入脏源码，不跳过失败或备份，不操作无关进程/工作区或NAS，不重放未知副作用。
- Evidence：本目录与父任务execution-log、候选pin和私密原始日志。发布及清理前必须另记GREEN experience-preflight。

## Worktree记录
预定应用C:/SpugHandoff/release/app-validated-1207，目标b711b76a329bf79ea66d79e85c1ee404ad573c09；维护C:/SpugHandoff/release/mt-validated-1207，目标7a17b29ba7539eeb8f2328d03c41c130be914a98。新提交无；合回不适用；两份目录已核验删除，Git登记与物理路径均不存在。构建/验证命令与结果随阶段写入execution-log及JSON。
