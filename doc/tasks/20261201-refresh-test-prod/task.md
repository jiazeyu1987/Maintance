# 更新 IntRuoyi 并同包发布两服
## Current Status
completed

## 目标与里程碑
用户授权更新 IntRuoyi 并发布测试58、正式57，验证打印助手；不发布59。此前20261201-update-test-prod已完成，本次为后续更新。用户再次回复旧确认框的同包晋级授权后，已明确告知按当前新包任务继续，未回退11月30日旧包。
1. completed：7890代理同步int_main；协调应用修复迁移登记及生产放行菜单真实历史路径；冻结5c58315696cb87e60ed23f41a4f7ef55bca91fc3。
2. completed：专属worktree构建2026-12-01-17-24-36，封包后清理超时以原包正式续办完成NAS上传，未重编译混包。
3. completed：测试发布/真实页面验收/原8调度恢复；同包正式晋级/维护态验收/开放/公开页验收/原7调度恢复。
4. completed：六项运行态门禁、8项数据库契约、菜单/版本说明/打印认证、来源绑定通过；3个自有worktree全部删除，稳定执行器保持。先记录ready_for_closeout，再完成收尾核验和最终记录。

## 设计约束检查
- 是否引入 fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，应用修复真实迁移基线后走既有不可变发布链。
- 是否存在临时补丁或绕过：否。未补业务数据、未改冻结快照校验、未重放旧SQL。

## 经验门禁
- Trigger：同步、构建、服务器发布、真实页面、调度控制和工作区清理。
- Preflight check：server-access/login-access/release-backup-restore/release-agent-checklist/worktree-memory及页面验收规则；核实际配置、目标起点、任务锁、登记、恢复依据，冻结已提交内容。
- Blocker：未知来源、未提交输入、迁移/契约失败、未排空、必要页面失败或未知文件均阻断相应动作。
- Verification：同包operation/manifest/IMAGE_TAG/实际双镜像/UP/200；页面及打印认证、原调度恢复、来源绑定、清理回执。
- Forbidden action：不混包、不重建失败历史、不猜补业务数据、不碰NAS挂载或59、不覆盖无关改动、不重复派发活动任务。
- Evidence：execution-log.md、release-result.json、page-acceptance.json、release-verification.md；私密原件保存在本任务受保护目录，秘密不入Git。

## BDD 与验证
Given 固定已提交源码及真实两服起点，When 专属隔离构建、测试验收后同包晋级，Then 两服运行同一目标提交、契约和真实基础页面通过、原调度恢复、任务工作区清理。
本任务未修改产品实现；应用侧修复由“更新 Git 代码”完成。本任务独立5项登记测试、正式迁移解析、真实两服两项新增迁移预检通过；未将发布冒烟冒称完整业务E2E或物理打印。失败候选与真实失败记录保留。

## 最终结论
两服同包2026-12-01-17-24-36 / 5c5831569；页面PASS_WITH_OBSERVATIONS。外部统计/头像失败和预声明只读工作台拦截逐项保留并评审，所有必要路径通过。详细范围、命令和证据见release-verification.md。
