# 接续发布结果（2026-12-05）

## 状态

blocked。沿用原任务和封存包2026-12-04-22-47-37，未重建。本轮测试发布JOB-a511086a35因`Registered baseline mismatch: test/images`失败，正式服未操作。

## 已验证事实

- 原构建恢复JOB-df2977aeef、前检JOB-841ed30fc8均成功；提交前本机无running/queued发布，历史interrupted均有resolution。
- 原任务通过真实页面暂停的8项调度回执完整：5624、5623、5621、5620、5610、5609、5601、5600。提交前及失败后fired=0、transactions=0、enabled=0，无活动ERP同步。
- 发布提交时记录起点为2026-12-04-10-07-17。后续观察前端已变为2026-12-05-01-02-02，页面sourceCommit为4fcb947654fe7862ab80b57e7048d101d9be15f8；本机发布任务中没有该releaseTag。
- 前端镜像由5d6e3e7a72c0变成5c5225e451c8；后端镜像221457470e6f、数据库schema和迁移台账摘要均未变。.env IMAGE_TAG仍为2026-12-04-10-07-17。
- 当前后端UP、前端HTTP200、maintenance=false，无runtimeOpeningPending或backupSourceBindingPending。这仅证明当前可用，不能证明未知前端版本完成发布验收。
- 原失败任务已终结；effectsStarted未设置，远端动作仅observe、stage-directory和verify-stage，没有deploy。因此本任务没有执行候选SQL迁移或容器替换；包准备写入已发生，不称零远端写入。

## 阻塞及后续

须确认另一来源发布的负责人、完成状态和版本保留意图。原originFingerprint与当前值不同，不能通过“起点未变”核销，也不能直接重派旧包或手改历史。需要按多机器接管门禁只读核远端实际清单、版本、锁、迁移和恢复依据；仅具体缺口阻塞对应动作。

8项调度保持暂停，避免在未知并发发布期间恢复writer。确认环境归属后，依据原回执通过真实前端精确恢复。本任务维护worktree `C:/SpugHandoff/release/mt-refresh-1204` 与应用验证worktree `C:/SpugHandoff/release/app-refresh-1204` 保留；原构建worktree此前已按恢复流程清理。本轮没有新生产代码提交，不提交阻塞中的交付。

## 证据

私密目录 `C:/SpugHandoff/release/private/refresh-test-prod-20261204/repaired-7e48ceecbf0a/`：publish-test-submission.json、publish-test-progress.json、failed-publish-job.private.json、continuation-baseline-drift.private.json、drift-release-info.private.json、test-observe.json、test-metadata.json、drain-test-history.private.jsonl及原scheduler回执。原始私密资料不提交。

执行从本任务既有隔离维护worktree进行：`test-actions.py snapshot/observe/publish-test/metadata`、`progress.py publish-test`、`drain-poll.py test`。只读证据脚本首轮误按封存manifest直接取baselines产生KeyError/AttributeError，未产生远端写入；随后按实际任务originState比较成功。保留原失败，未改应用或发布执行器。

## Latest clarification and verified restoration
User confirmed another-machine temporary frontend and selected current int_main only. Original frontend retained by temporary activation was restored under public lock; temporary container retained stopped. First restoration failed before any subprocess launch due Python3.6; second completed exact container switch but incorrect localhost HTTP probe failed. Both failures retained. Independent configured-ingress verification and exact original fingerprint passed. Formal resolve-task JOB-db68fb47a4 succeeded; no manual baseline or failed-history edits. Same sealed224737 is continuing through new prerequisite JOB-e64e13c204. Production not yet changed.
