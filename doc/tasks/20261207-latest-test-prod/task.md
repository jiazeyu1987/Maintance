# 最新 IntRuoyi 测试服发布并晋级正式服

## Current Status
completed — 两服同包发布、独立运行/数据库合同/真实页面验证、原调度恢复、自有临时工作区清理和稳定执行器路径核验均通过。最终脱敏记录单独提交。

## 目标
更新最新int_main已提交代码，隔离构建同一个不可变发布包，先发布测试服并通过真实验证，再将该包晋级正式服。用户目标仅测试服和正式服，不扩大到审查服。

## 里程碑与验证
1. 核主程序私密配置中的真实仓库路径、远端int_main、当前提交、工作区脏改动及两服运行/锁/调度起点。
2. 新建本次专属维护和应用临时工作区，目标提交固定，执行构建前检与构建；只纳入已提交源码。
3. 发布测试服，核SUCCESS/manifest/IMAGE_TAG/双镜像/health UP/HTTP200，并走真实前端登录、版本及变更说明。
4. 标记同包测试通过，晋级正式服，完成同等运行态与页面验收；核原调度恢复和迁移合同。
5. 记录端到端各阶段耗时，恢复稳定控制台，合回必要提交并验证、删除自有临时工作区，最终提交任务记录。

### 当前证据
- 里程碑1完成：目标ba733cc848c20c6e1050999fa3a3414291118f31，维护f16f7681ecec1af6569db97aed227a95ac2595be；两服实际起点2026-12-06-19-39-58，健康正常，无活动发布。
- 里程碑2验证完成：应用C:/SpugHandoff/release/app-latest-1207、维护C:/SpugHandoff/release/mt-latest-1207均固定提交。源码/迁移预检、前端106项和后端383项测试PASS。通用前检Docker超时已真实复查通过，审查服范围外失败保留，见build-scope-preflight.json。
- 本轮专属构建worktree C:/SpugHandoff/release/build/2026-12-07-13-09-12固定ba733cc84，已无新提交且删除。后端构建616秒、前端依赖334.6秒（1119缓存复用/0下载）、前端编译851秒；完整命令及验证见execution-log.md、validate.py和release-timings.json。
- 里程碑2完成：候选2026-12-07-13-09-12封存及NAS保存成功；构建清理超时原失败保留，通过同一清理worker退出回执及正式retry续办，无重新构建。
- 里程碑3完成：JOB-da59db54f8成功；独立实际运行/镜像/10项数据库合同核验PASS，9项真实只读页面验收PASS_WITH_OBSERVATIONS。测试服原8项调度已真实前端恢复。
- 里程碑4完成：mark-tested JOB-1e583bfa6a、promote-prod JOB-6bacfea4a2、accept-prod JOB-0f410342c5均成功；两服实际同包、UP/200、数据库合同及9项只读页面验证通过，测试8项和正式7项原调度全部恢复。
- 里程碑5完成：两个自有验证工作区均由正式清理器删除，Git exit0、目录与登记消失；分别核25,731/5,957受控文件，无新提交，无须融合。final-release-evidence.json、release-timings.json、两份cleanup回执和console-closeout.json完整。稳定执行器原路径保持，本机8081未改动。

## 设计约束检查
- 是否引入fallback/降级/吞异常：否。
- 是否从根因和长期维护角度解决：是，沿用正式不可变包和恢复机制。
- 是否存在临时补丁或绕过：否。

## 经验门禁
- Trigger：最新代码发布、测试成功晋级正式、优化后首次真实发布。
- Preflight check：读release-backup-restore/server-access/login-access/worktree-memory及命中checklist；核唯一执行器、v2只读状态API、原环境/锁和恢复责任。候选容量同设备合并，停写前复查；临时worktree新建且只使用固定已提交输入。
- Blocker：未知并发发布/起点漂移/缺恢复依据/空间不足/不可变包或迁移合同不符/真实页面验证失败/未知工作区改动。
- Verification：同releaseTag测试成功后晋级正式；操作终态、清单、配置、镜像、健康与真实页面全部核实；记录缓存/构建/上传/备份/验收/清理耗时。
- Forbidden action：不改历史、不拼接多轮tag、不把未提交代码封包、不跳过备份或恢复合同、不操作NAS/其他任务资产，不因观察超时重派活动任务。
- Evidence：execution-log.md、脱敏预检/构建/发布/页面/收尾回执；私密配置及原始状态不提交。
