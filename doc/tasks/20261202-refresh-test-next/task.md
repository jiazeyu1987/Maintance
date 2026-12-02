# 更新最新代码并仅发布测试服
## Current Status
completed
## 目标与里程碑
前序 release-completion-audit 已 completed。按新的用户目标同步 IntRuoyi int_main，固定最新提交，在本任务专属 worktree 构建并发布测试58，完成真实页面和运行态验收、调度恢复及清理记录提交。
1. 核真实远端、当前分支和测试服发布锁/运行版本。
2. 固定提交、独立 worktree、迁移登记与目标预检、构建原包。
3. 测试发布及真实页面/版本/变更说明/健康/镜像验收。
4. 恢复原调度，清理自有工作区，提交记录。
## 设计约束检查
- 是否引入 fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，按已提交源码和正式发布契约执行。
- 是否存在临时补丁或绕过：否。
## 经验门禁
- Trigger：新的仅测试服发布目标。
- Preflight check：按 test-release-preflight、server/login-access、release-backup-restore、worktree-memory 和发布checklist核配置、原job、锁和实际提交；7890连接Git。
- Blocker：未知并发发布、未登记迁移、目标预检失败、未知数据漂移或必要页面失败。
- Verification：同包operation成功、manifest、IMAGE_TAG、实际双镜像、UP/200、真实页面/变更说明一致，无pending；原调度恢复与自有worktree删除。
- Forbidden action：不操作正式57或59，不执行mark-tested/promote-prod/promote-backup，不补业务数据，不包含未提交源码，不重复派发活跃任务。
- Evidence：本任务execution-log.md及私密证据目录。
## BDD
Given 最新已提交int_main与授权测试58，When 通过正式发布链部署，Then 测试服运行固定候选并真实验收通过，正式服不变。

## 当前证据与下一步
运行发布已完成：同包223951/82e经原包续办JOB-895ad6b3f6成功，测试预检JOB-c3c88a210c与发布JOB-95ecb3f957成功，实际远端OP-355c2ccee503e50950ef成功且worker停止。运行态、9项真实只读页面检查通过；观察项逐条评审，签名图片初始化未验收且明确保留。原8调度已真实恢复、数据库enabled8。当前ready_for_closeout，待自有失败构建212740及预检refresh-test工作区清理、slot10释放、最终运行态复核和记录提交。新构建223951工作区已清理且无新提交，稳定执行器68024保持。以下为历史进展，不覆盖当前结论。
最新状态：JOB-0737a74061/tag223951已通过前后端编译、完整镜像构建和实际离线后端校验（38.562秒、无网络/无数据库凭据），发布包728616960字节已sealed。当前publish-original-package-to-nas内部先执行正式worktree归属检查，未返回失败；执行器68024存活、CPU138.03->141.11秒持续推进。诊断镜像清理PASS。测试服仍未暂停调度或部署；待构建终态、预检、真实调度排空、部署与页面验收。不得把sealed等同完整build成功。
最新有效tag=2026-12-02-22-39-51，JOB-0737a74061正在freeze-source，actualGit61536/69984/39520存活；新专用buildworktree=build/2026-12-02-22-39-51。同提交82e，不重派。测试action及验收范围更新223951，212740只作为失败历史，不部署。仍未暂停调度或操作测试业务数据。
当前有效构建改为JOB-0737a74061（attempt2），固定同一82e，tag待正式构建器分配；原JOB-e942328408/212740已failed，不得用于发布。原轮前后端编译通过，Docker创建首个镜像报BuildKit Ping no-such-job。诊断镜像成功生成但首轮输出WindowsException，第二次相同上下文诊断exit0/18s/无异常PASS；原失败均保留，未重启Docker或服务器。仅按既有正式流程新建构建，不伪造原job成功。后续progress.py须传2，测试action固定tag须待新tag后更新。自有失败build/212740及诊断image待安全收尾，不触碰他人资产。
当前原构建已进入compile-backend，Java53584存活且CPU累计174.0->212.2秒，未出现失败终态。后台编译尚未完成，前端构建、封包、测试发布与验收均待执行。已补本轮只读页面验收范围，当前只验证旧版登录，不将其算作新版本验收。
唯一构建JOB-e942328408已运行，tag2026-12-02-21-27-40，构建工作区C:/SpugHandoff/release/build/2026-12-02-21-27-40，冻结82e019887。已通过来源真实登录/GxP读取和存储认证，当前freeze-source；live Git子进程运行，不重派。测试旧版真实登录PASS_WITH_OBSERVATIONS（两项同一外部统计连接失败逐项评审），尚未暂停调度或部署。原11a2为专属预检工作区起始点，当前已更新为82e，无自有新提交。
源码修复已推送82e01988789eadbbcf567637fcbb77ee17246f81，本轮专属worktree已detached切到该精确提交，无新提交、干净，slot10不启动服务。独立7项源码测试、960迁移解析/三环境本地登记计划/历史封包完整性通过，测试58四项真实只读预检通过；正式/59未远程访问。下一步固定82e构建和仅测试发布，旧163434保持运行至新构建通过。主工作区既有改动、其他任务工作区与历史失败保留。构建后不追逐其他新增提交。

## 最终收尾

实测审计 audit-closeout.py PASS，详见 release-result.json。三个自有临时工作区均已物理删除且无 Git 登记；未产生源码新提交，无须合回 int_main。槽位 10 已释放，稳定执行器 PID 68024 的创建时间和 cwd 保持原值，未修改其他任务资源。失败构建目录删除曾报告超时，实际删除完成后凭先前外部 ownershipVerified 回执续办复核通过；续办结果 verifiedTrackedFiles=0 表示当时目录已经不存在，并不表示初次删除前跳过了文件校验。

构建操作为正式 build-release（原失败保留，由 resolve-task 续办同包）；测试操作为 check-prerequisites -> publish-test。最终验证执行 test-actions.py snapshot/observe/metadata、final-runtime.py、真实页面 menu-page-check.cjs、调度恢复、cleanup-owned-worktrees.py、release-slot.ps1 与 audit-closeout.py。命令与失败历史均保留。未执行 mark-tested、promote-prod 或 promote-backup。
