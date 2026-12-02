# 测试服发布验证

## 发布结果

测试服 172.30.30.58 已发布 `2026-12-02-22-39-51`，固定源码提交 `82e01988789eadbbcf567637fcbb77ee17246f81`。源码同步后按冻结提交构建，不把后续并发开发改动混入发布包。本轮不晋级正式服或审查服。

- 目标预检 `JOB-c3c88a210c`、测试发布 `JOB-95ecb3f957` 均 succeeded。
- 真实远端部署 `OP-355c2ccee503e50950ef` succeeded。
- manifest、远端 IMAGE_TAG、实际 backend/frontend 镜像 ID 与 tag 一致；后端 UP、前端 HTTP 200，非维护且无运行开放或备份来源绑定 pending。
- after-migrations、before-backend-open、before-public-open 三阶段数据库全量契约各 10 项通过。
- 真实登录、菜单导航及分组、操作日志、证书下载审计、租户公共权限只读、个人签名凭据只读、版本和变更说明共 9 项通过。
- 原有 8 项调度已通过真实页面恢复，独立数据库检查 enabled=8。未新增业务数据。

## 观察项与验收边界

页面验收为 PASS_WITH_OBSERVATIONS，10 条原始观察逐条保留：外部统计连接异常、外部头像 502，以及预先约定只读边界拦截工作台 POST 和签名图片自动初始化 POST 的伴随错误。截图保留签名图片区 Network Error；签名凭据 GET 与独立凭据控件检查通过，但不宣称图片初始化、上传、激活、完整签名业务、工作台业务、完整交接流程或实物打印已验收。订单及下载审计空列表为真实数据结果，不补造测试记录。

## 失败与恢复证据

首轮构建 `JOB-e942328408` 在 Docker BuildKit Ping 阶段失败。相同上下文复查成功，但未断言瞬态故障根因已根治。第二轮 `JOB-0737a74061` 编译、镜像和离线产物契约通过，封包后清理 worktree 超时；通过正式原包续办 `JOB-895ad6b3f6` 完成清理与 NAS 上传，未重新构建或改写原失败记录。

页面验证前两次分别因菜单父级导航遗漏、个人中心选择器歧义失败；保留原始证据，修正验证器后第三次完整执行通过，未修改产品或用接口代替前端操作。

## 工作区与收尾

本任务工作区：预检 `C:/SpugHandoff/release/refresh-test-20261202`、失败构建 `C:/SpugHandoff/release/build/2026-12-02-21-27-40`、成功发布包构建 `C:/SpugHandoff/release/build/2026-12-02-22-39-51`，均固定上述源码，无本任务新源码提交，无须合回 int_main。构建由正式 build-release 动作执行；验证命令、源码测试与构建过程见 execution-log.md 及同目录辅助脚本。

当前运行态验证完成，最终清理状态以 `release-result.json` 的实测审计为准；未生成该 PASS 结果前任务保持 ready_for_closeout。仅清理自有工作区与槽位，保持稳定执行器和其他任务资源不变。

私密原始证据位于 `C:/SpugHandoff/release/private/refresh-test-20261202`，不提交凭据、登录响应或私密页面数据。

## 最终收尾

实测审计 audit-closeout.py PASS，详见 release-result.json。三个自有临时工作区均已物理删除且无 Git 登记；未产生源码新提交，无须合回 int_main。槽位 10 已释放，稳定执行器 PID 68024 的创建时间和 cwd 保持原值，未修改其他任务资源。失败构建目录删除曾报告超时，实际删除完成后凭先前外部 ownershipVerified 回执续办复核通过；续办结果 verifiedTrackedFiles=0 表示当时目录已经不存在，并不表示初次删除前跳过了文件校验。

构建操作为正式 build-release（原失败保留，由 resolve-task 续办同包）；测试操作为 check-prerequisites -> publish-test。最终验证执行 test-actions.py snapshot/observe/metadata、final-runtime.py、真实页面 menu-page-check.cjs、调度恢复、cleanup-owned-worktrees.py、release-slot.ps1 与 audit-closeout.py。命令与失败历史均保留。未执行 mark-tested、promote-prod 或 promote-backup。
