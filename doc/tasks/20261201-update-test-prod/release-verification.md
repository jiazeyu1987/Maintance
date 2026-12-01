# 两服同包发布验收

发布、运行验收、调度恢复及任务工作区清理均完成。

- 应用提交：6354729324a5b2da7438ea538a1cdec5805e0863。
- releaseTag：2026-12-01-06-57-17。
- package SHA256：a10afafe625af72b9ce156ed53fb2ac16818b244ce66d58bdd376d40370d1832。
- manifest SHA256：18255bcb455e7640c914103bd642352e059fa84a1bfb5a919aba045c01d12e08。
- 测试发布 JOB-d24c146e77 / OP-b0a0066f9bd26afd8d57 成功；技术版本、迁移和登录验收通过。
- 正式预检 JOB-397bbe9913、晋级 JOB-077f20588d / OP-829c8f1bd6a93e90aaf5、开放 JOB-3191a40dec / OP-4a1091c1c779e417951e 全部成功。
- 两服 manifest、IMAGE_TAG、实际前后端镜像身份一致，backend UP、frontend HTTP 200、非维护，runtimeOpeningPending 与 backupSourceBindingPending 均为 false。
- 两服迁移后、启动就绪、后端开放前、公开开放前全部 7 项数据库合同通过。迁移前路线预检只执行已审定合同，不把候选新结构提前当作当前结构要求；未放宽迁移后的完整验证。
- 两服真实公开登录、智能排产菜单、排产工单列表响应、版本浮层和变更说明通过；当前账号列表为既有空列表，不伪造业务数据。
- 两服打印助手实际 public URL、真实票据及认证 iframe 通过。未执行物理打印或完整业务写入 E2E。
- 测试原启用 8 项调度、正式原启用 7 项调度经真实页面恢复，其余暂停状态保持。

## 页面观察项

逐次保留全部原始事件，按发布页面验收规则判定 PASS_WITH_OBSERVATIONS。公开菜单两服各 5 条；测试打印 7 条、正式打印 5 条；正式维护态菜单与打印各 5 条。5 条为外部统计脚本连接关闭及对应 console 两条，加事前只读保护拦截非必要 workbench/context 请求及对应失败/console 三条。7 条另含外部头像 502 及 console 两条。调度阶段各 7 条同样逐项核对。必需登录、菜单请求、版本和打印认证均成功，无未知 pageerror 或业务失败；观察项未修复，不建立全局忽略规则。

## 本轮修复及恢复

维护工具 e1d2af923a078e4842dc67feecd3354baf2b4722 已融合、推送、安装，71 项回归通过。应用启动依赖修复由 Git 更新任务交付 635472932，本轮两服实际启动成功。此前候选 2026-12-01-02-09-49 启动失败及测试恢复记录完整保留，不计为成功发布。

本包首次构建仅在已封存后的 worktree 删除阶段超时；正式原包续办 JOB-99dcd5fbcf 成功，未重编译或替换封存包。测试发布保存 SQL、Redis、MinIO 绑定恢复点；正式沿用已确认 external 恢复策略，不声称本轮重新生成正式全量备份。未补造业务数据、改写冻结快照、操作 NAS 挂载或部署 59。

私密回执位于 C:/SpugHandoff/release/private/update-test-prod-20261201；密码、令牌、原始业务数据及私密配置不提交。

## 工作区收尾
维护工作区 maint-update-20261201（c8ef54e）及应用预检 app-preflight-20261201（3a3e32ecb）、app-startupfix-20261201（635472932）均经正式清理器核验后删除；Git登记和物理路径均不存在。维护实现e1d2af9已融合并回归71项通过；应用预检无新提交。两轮构建工作区均已通过原包续办清理。稳定执行器PID66112仍从C:/SpugHandoff/release/source/ops/spug/release-center运行，不依赖临时目录。
