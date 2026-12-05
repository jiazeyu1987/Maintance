- 2026-12-04 refresh-test-prod: user goal latest IntRuoyi -> test58 -> same package prod57. Synchronized frozen aa59d211c, dedicated worktrees, migration registration/history PASS and isolatedMySQL PASS. Frontend702checks found12failures;9 source/test-contract items referred to authorized IntRuoyi thread,3 missing-browser items handled locally. No new server deployment yet; no59; credentials omitted.

- 2026-12-04 refresh-test-prod: independently audited sealed candidate 2026-12-04-22-47-37 during original build closeout; 1337 file digests, 10 database checks and original package digest PASS. No remote deployment or data mutation; final build/NAS/cleanup still pending.

- 2026-12-05: 用户要求继续发布聊天；沿用20261204-refresh-test-prod，先只读核原任务/当前运行态/调度排空，再从专用维护worktree提交同包publish-test；正式晋级依赖测试验收。凭据仅私密配置。

- 2026-12-05 验证结果：publish-test JOB-a511086a35在部署前因test/images漂移失败；只读比较确认前端出现本机无记录的010202/4fcb9476，后端与schema/ledger不变，UP200；调度8项仍暂停。保留原包/失败/worktree，待确认并发发布归属。

## 2026-12-05 refresh-test-prod continuation
- User clarified other-machine temporary frontend; explicitly requested current int_main only. Bound source7e48ceecbf0a and sealed release224737; excluded Word4fcb9476.
- Read-only container/manifest/lock/recovery-controller checks followed by scoped original-container restoration; retained temporary container and all failed receipts. Formal full fingerprint/UP200 verification PASS; resolve-task preserves original failed publication before same-package retry. No credentials logged.

- 2026-12-05 user requested updating latest IntRuoyi before publication; remote20fa2d04b verified. Old retry withdrawn, original failed attempt preserved; inspect-resumption confirms test100717 healthy and no active jobs. Restore original8 schedulers before new isolated build.

- 2026-12-05 最新代码发布续办：20fa2d04b已同步，93份既有文件摘要保持。两份测试契约修正提交d7a029af8，合入int_main后隔离验证前端752、后端280全部通过；正常推送及远端精确SHA核验成功。首次推送未提供hook所需Python路径而失败，补充已确认运行时PATH后原hook完整通过，未跳过门禁。新构建JOB-c5b7e6e42d已提交一次；等待原任务，不重派。原8项测试调度已恢复，新部署前再按新回执暂停。无凭据输出。
- 2026-12-05 新包021952构建已由正式恢复JOB-41fbb6b5b7完成原封存包收口，原清理超时保留。测试发布JOB-06942aa0d3成功：d7a029af8、双镜像和清单一致、UP/200、开放完成、10项数据库契约及9项真实页面通过；全部观察单独归因，未宣称业务写流程通过。测试8项原调度已按真实UI恢复。独立验证器曾将规范化包身份误当文件摘要，依据正式契约修正后两种摘要各自验证通过。当前同包正式前检JOB-a1a1dafe29，尚未宣称正式发布完成。
- 2026-12-05 同包021952正式部署JOB-2bd2352b14及开放JOB-101761e472成功；两服独立manifest/env/双镜像/UP200、全部10项数据库契约及各9项真实页面通过，原8/7调度恢复。三个工作区已删除、slot11释放、端口守卫通过。旧app1204残留被其他任务本机8081前端共享esbuild硬链接占用，依AGENTS未停止该进程，已询问短暂停止及原路径恢复许可；发布成功但任务收口blocked，最终记录未提交completed。无凭据输出。


- 2026-12-05 最终收口：用户明确允许短暂停止并恢复本机8081前端。原进程链及控制台宿主身份核验后，正式清理器完成app-refresh-1204残留删除，全部任务工作区登记和物理路径均清除，slot11已释放。按原脚本、cwd及受保护环境恢复前端，根进程62880/Vite65576；冷启动首次就绪超时保留，后续首页与Vite客户端HTTP200通过，48081后端和稳定发布执行器未重启。两服同一021952包运行态再次复核PASS；final-release-proof.json为PASS，任务completed，最终任务记录单独提交。无凭据输出。
