# 两服发布完成性复核
## Current Status
completed
当前进展：同包测试和正式发布、页面与运行态、调度恢复、两处专属worktree清理均已通过，稳定执行器保持原路径。最终证据审计PASS：7项任务记录（含保留失败核销）、10份页面评审、2处工作区删除；发布记录已提交92fe51a并经7890推送int_main；最终审计复跑PASS。
## 目标与里程碑
活动目标再次要求更新IntRuoyi并发布测试58/正式57。前序20261201-release-goal-reaudit已completed并推送99fe028。先确认当前远端int_main、两服实际运行与前序交付绑定；存在新代码或漂移则继续对应工作，无变化不重复停服发布。
1. 远端源码、本机分支和固定发布包身份。
2. 两服实时版本、镜像、健康、来源绑定与前序成功操作证据。
3. 形成复核结论，必要时启动新的隔离发布。
## 设计约束检查
- 是否引入fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，以当前真实状态证明交付。
- 是否存在临时补丁或绕过：否。
## 经验门禁
- Trigger：活动目标再次复核已完成发布。
- Preflight check：按server-access、release-backup-restore、发布checklist核固定目标及原job；经7890查真实远端，不把历史报告当现场。
- Blocker：源码变化、运行态不符、原任务未决、恢复或来源绑定pending。
- Verification：同提交/包/实际镜像/IMAGE_TAG，UP/200，非维护、无pending，成功操作与前序真实页面证据匹配。
- Forbidden action：不重复部署已完成包、不混包、不补数据、不碰59、不覆盖他人文件；有新发布时必须新建专属worktree。
- Evidence：本任务execution-log.md及前序已提交release-result/page-acceptance。
## BDD
Given 前序已完成发布，When 真实远端和两服再次核验，Then 仅在当前源码和运行态及必要交付全部一致时确认目标完成。
